/* gb_play.js - the played tasks: one frame for every question, and the engines that fill its stage.
   Copied into each module's assets/ by design_system.py, never edited there. gb_task.js runs the set (one question after
   another, the class timer, the team, the report); here a question is played. A page built by play_pages.py holds, for each
   question, <div class="lab" data-lab="play" data-play="..."> with the question's data; GB_MECH.play mounts it.

   The frame has the same three places for every question:
     the brief (left)   - the situation, the job in one sentence, the step to do now; at the end, what happened and why
     the stage (right)  - the thing itself, large, drawn at 952 x 708 and fitted to the tablet
     the bar (bottom)   - what just happened, and one button that says what it does or what is still missing
   An engine draws on the stage from data and reports through `ui`. It never draws its own title, button or result.
   Tap only: nothing is dragged. How each kind is written: references/play.md. */
(function () {
  'use strict';
  const NS = 'http://www.w3.org/2000/svg';
  const engines = {};
  const CSS = document.currentScript && document.currentScript.src.replace(/\.js(\?.*)?$/, '.css$1');
  const P = window.GBPlay = { engines, speed: 1, last: null, engine(name, info, make) { engines[name] = { info, make }; }, mount };

  function el(tag, cls, parent, html) {
    const n = document.createElement(tag);
    if (cls) { n.className = cls; }
    if (html != null) { n.innerHTML = html; }
    if (parent) { parent.appendChild(n); }
    return n;
  }
  function svg(tag, attrs, parent, text) {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) { n.setAttribute(k, attrs[k]); }
    if (text != null) { n.textContent = text; }
    if (parent) { parent.appendChild(n); }
    return n;
  }
  P.el = el; P.svg = svg;
  /* a drawing of words and data (n2d.js) made after the page opened; end: as its last step leaves it */
  function drawN2d(host, end) {
    const spec = document.querySelector(host.getAttribute('data-n2d'));
    if (!window.N2D || !spec || host.__n2) { return; }
    host.__n2 = window.N2D.mount(host, JSON.parse(spec.textContent)); if (end) { host.__n2.go(host.__n2.count - 1, true); }
  }
  P.drawN2d = drawN2d;
  P.pick = (a) => a[Math.floor(Math.random() * a.length)];
  P.between = (a, b, dec) => +(a + Math.random() * (b - a)).toFixed(dec || 0);
  P.shuffle = (a) => { const b = a.slice(); for (let i = b.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [b[i], b[j]] = [b[j], b[i]]; } return b; };

  let stop = null;

  /* a 1280 x 800 frame that fills the screen: a taller screen gets a taller frame, a wider one a wider brief beside the same stage */
  function fit(tk) {
    const w = tk.parentNode.clientWidth || 1280, h = tk.parentNode.clientHeight || w * .625, k = Math.min(w / 1280, h / 800), wide = w / k, tall = h / k;
    const side = Math.round(Math.max(328, Math.min(wide - 952, wide * .36)));
    tk.style.width = wide + 'px'; tk.style.height = tall + 'px'; tk.style.transform = 'scale(' + k + ')';
    tk.style.gridTemplateColumns = side + 'px minmax(0,1fr)'; tk.classList.toggle('wide', side > 400);
    const s = Math.min(1, (tall - 92) / 708), st = tk.querySelector('.stage'); st.style.transform = 'translate(-50%,-50%) scale(' + s + ')';
    tk.querySelector('.hold').style.background = getComputedStyle(st).backgroundColor;
  }
  P.fit = fit; const frames = new Set(); window.addEventListener('resize', () => frames.forEach((n) => { if (n.isConnected && n.offsetWidth) { fit(n); } }));

  /* what a wrong answer may show before the class debrief (task.later): only the trainee's own answer and what it caused */
  function mount(root, task, on) {
    on = on || {}; if (stop) { stop(); }
    let alive = true;
    const timers = [], picked = [];
    stop = () => { alive = false; timers.forEach(clearTimeout); };
    const e = engines[task.engine];
    root.innerHTML = '';
    const tk = el('div', 'tk', root);
    tk.dataset.state = 'play'; tk.dataset.engine = task.engine;

    const brief = el('div', 'brief', tk);
    if (task.place) { el('p', 'b-place', brief, task.place); }
    const play = el('div', 'b-play', brief);
    if (task.situation) { el('p', 'b-sit', play, task.situation); }
    el('p', 'b-lab', play, 'Your job');
    el('h2', 'b-job', play, task.job);
    const list = el('ol', 'b-steps', play);
    const count = el('p', 'b-count', play);
    const foot = el('div', 'b-foot', brief), help = el('button', 'b-help', foot, 'Show me where to start');
    const res = el('div', 'b-res', brief);

    const hold = el('div', 'hold', tk), stage = el('div', 'stage', hold);
    /* every picture opens full screen (the page's viewer, gb_deck.js): a tap on it does, unless that tap is the answer - then a button beside the help */
    const see = (w) => { const p = w && w.querySelector('img,svg'); if (p && window.GBZoom) { window.GBZoom.open(p); } };
    stage.addEventListener('click', (e) => {
      if (e.target.closest('button')) { return; }
      const w = e.target.closest('.photo') || (e.target.matches('.scrim') ? stage.querySelector('.photo') : null);
      if (w && !w.matches('.hit,.live')) { see(w); }
    });
    const bar = el('div', 'bar', tk);
    const msg = el('p', 'msg', bar); msg.setAttribute('aria-live', 'polite');
    const btn = el('button', 'go', bar);
    let onGo = null, ended = false, good = false, engine = null;
    btn.onclick = () => { if (onGo && !btn.disabled) { onGo(); } };

    const ms = (t) => t / P.speed;
    const ui = {
      w: 952, h: 708, stage, el, svg, task,
      after(t, fn) { timers.push(setTimeout(() => { if (alive) { fn(); } }, ms(t))); },
      every(t, fn) { let on = true; (function next() { timers.push(setTimeout(() => { if (alive && on) { fn(); next(); } }, ms(t))); }()); return () => { on = false; }; },
      frame(fn) { let last = performance.now(); const nextFrame = (f) => P.speed > 1 ? setTimeout(() => f(performance.now()), 16) : requestAnimationFrame(f); (function f(now) { if (!alive) { return; } const dt = Math.min(0.1, (now - last) / 1000) * P.speed; last = now; if (fn(dt) !== false) { nextFrame(f); } }(last)); },
      steps(words) { list.innerHTML = ''; words.forEach((w) => el('li', '', list, w)); ui.step(0); },
      wait(t) { btn.style.setProperty('--wait', t ? t / P.speed / 1000 + 's' : '0s'); btn.classList.toggle('waiting', !!t); },
      /* may the right answer be shown now */
      open: () => !task.later,
      step(i) { [...list.children].forEach((li, k) => { li.className = k < i ? 'did' : k === i ? 'now' : ''; }); },
      count(words) { count.innerHTML = words || ''; },
      msg(words, tone) { msg.innerHTML = words || ''; msg.className = 'msg' + (tone ? ' ' + tone : ''); },
      /* fn given: the button works. No fn: it shows what is still missing. */
      go(words, fn) { btn.textContent = words; onGo = fn || null; btn.disabled = !fn; },
      noGo() { btn.style.visibility = 'hidden'; },
      ended: () => ended,
      pick(k) { if (k) { picked.push(k); } },                 /* the key of a choice made, for the class debrief */
      done(ok, r) {
        if (ended) { return; }
        ended = true; good = ok; tk.dataset.state = ok ? 'ok' : 'no'; btn.style.visibility = '';
        res.innerHTML = '';
        /* a result list on the stage takes the largest of its three sizes that fits */
        stage.querySelectorAll('.path').forEach((p) => { p.classList.add('roomy'); if (p.scrollHeight > p.clientHeight) { p.classList.remove('roomy'); if (p.scrollHeight > p.clientHeight) { p.classList.add('dense'); } } });
        el('p', 'r-mark', res, ok ? '✓' : '✗');
        el('h2', 'r-head', res, r.head || (ok ? 'Right' : 'Not yet'));
        if (r.what) { el('p', 'r-what', res, r.what); }
        const list = (r.list || []).map((x) => ok || !task.later ? x : { ok: x.ok, w: x.s === undefined ? x.w : x.s }).filter((x) => x.w);
        /* what went wrong comes first, and no more of it than fits the panel: the rest is marked on the stage */
        if (list.length) { const u = el('ul', 'r-list', res), rows = list.filter((x) => !x.ok).concat(list.filter((x) => x.ok)), few = rows.length > 6 ? rows.slice(0, 5) : rows; (few === rows ? list : few).forEach((x) => el('li', x.ok ? 'y' : 'n', u, '<b>' + (x.ok ? '✓' : '✗') + '</b><span>' + x.w + '</span>')); if (few !== rows) { el('li', 'more', u, '<span>and ' + (rows.length - few.length) + ' more</span>').dataset.n = rows.length - few.length; } }
        const why = ok || !task.later ? task.why : task.brief;
        if (why) { el('p', 'r-lab', res, ok || !task.later ? 'Why' : 'Look again'); el('p', 'r-why', res, why); }
        if (!ok && task.later) { el('p', 'r-later', res, 'The class goes through the right answer together.'); }
        for (let u = res.querySelector('.r-list'); u && res.clientHeight && res.scrollHeight > res.clientHeight + 2 && u.children.length > 2;) {      /* the panel is not scrolled: what does not fit is counted */
          const m = u.querySelector('.more'), k = m ? +m.dataset.n : 0; if (m) { m.remove(); } u.lastElementChild.remove(); el('li', 'more', u, '<span>and ' + (k + 1) + ' more</span>').dataset.n = k + 1;
        }
        ui.msg(r.bar || '');
        P.last = { ok, task: task.id, said: r.said };
        if (on.done) { on.done(ok, String(r.said || '').replace(/<[^>]+>/g, ''), picked); }
        const then = on.next ? on.next() : { w: e.info.varies ? 'Again, with new values' : 'Try again', go: () => mount(root, task, on) };
        ui.go(then.w); setTimeout(() => ui.go(then.w, then.go), P.speed > 1 ? 0 : 900);      /* a second tap never skips the result */
      },
      /* a ring on the stage round the thing to tap first */
      ring(x, y, w, h, words) {
        stage.querySelectorAll('.ring').forEach((n) => n.remove());
        const r = el('div', 'ring', stage); r.style.cssText = 'left:' + (x - 6) + 'px;top:' + (y - 6) + 'px;width:' + (w + 12) + 'px;height:' + (h + 12) + 'px';
        const t = el('span', y > 90 ? '' : 'below', r, words);
        if (x + w / 2 > 640) { t.style.left = 'auto'; t.style.right = '0'; }
        setTimeout(() => r.remove(), ms(3600));
      },
      /* a label that would leave the stage is moved back onto it */
      keep(n) {
        const k = stage.getBoundingClientRect().width / 952 || 1, a = stage.getBoundingClientRect(), b = n.getBoundingClientRect(), over = (lo, hi, A, B) => (lo < A ? A - lo : hi > B ? B - hi : 0) / k;
        const x = over(b.left, b.right, a.left + 6, a.right - 6), y = over(b.top, b.bottom, a.top + 6, a.bottom - 6); if (x || y) { n.style.transform = 'translate(' + x + 'px,' + y + 'px)'; }
      },
      ringOn(node, words) {
        if (!node) { return; }
        const k = stage.getBoundingClientRect().width / 952, a = stage.getBoundingClientRect(), b = node.getBoundingClientRect();
        ui.ring((b.left - a.left) / k, (b.top - a.top) / k, b.width / k, b.height / k, words);
      },
      /* a photograph over the whole stage; returns how to turn a % of the photo into stage px */
      photo(p, box, how) {
        const b = box || [0, 0, 952, 708], wrap = el('div', 'photo', stage);
        wrap.style.cssText = 'left:' + b[0] + 'px;top:' + b[1] + 'px;width:' + b[2] + 'px;height:' + b[3] + 'px';
        if (!p) { wrap.classList.add('none'); return { wrap, im: wrap, at: (x, y) => [b[0] + b[2] * x / 100, b[1] + b[3] * y / 100], sx: b[2] / 100, sy: b[3] / 100, k: 1 }; }
        let im;
        if (p.node) {
          im = el('div', 'drawn', wrap); how = 'contain';
          if (p.n2d) { im.innerHTML = '<div class="n2d-still" data-n2d="' + p.n2d + '" data-n2d-end style="width:100%;height:100%"></div>'; setTimeout(() => drawN2d(im.firstChild, true), 0); } else { im.appendChild(document.getElementById(p.node).firstElementChild.cloneNode(true)); }
        } else { im = el('img', '', wrap); im.src = p.src; im.alt = p.alt || ''; if (p.credit) { im.dataset.credit = p.credit; } }
        if (how === 'contain') { wrap.classList.add('whole'); }
        const k = Math[how === 'contain' ? 'min' : 'max'](b[2] / p.w, b[3] / p.h), dx = (b[2] - p.w * k) / 2, dy = (b[3] - p.h * k) / 2;
        im.style.cssText = 'left:' + dx + 'px;top:' + dy + 'px;width:' + p.w * k + 'px;height:' + p.h * k + 'px';
        return { wrap, im, at: (x, y) => [b[0] + dx + p.w * k * x / 100, b[1] + dy + p.h * k * y / 100], sx: p.w * k / 100, sy: p.h * k / 100, k };
      },
      /* a real instrument filling a box, its display alive: p its photograph, L where the display is on it (centre and size in %) */
      device(p, L, box, zoom, chars, unit) {
        const b = box, lcd = (parent, x, y, w, h, high, css) => { const size = Math.min(high, w * .9 / (.62 * (chars || 1))); const n = el('div', 'lcd', parent); n.style.cssText = 'left:' + (x - w / 2) + 'px;top:' + (y - h / 2) + 'px;width:' + w + 'px;height:' + h + 'px;font-size:' + size + 'px;' + css; return n; };
        if (!p) { const c = el('div', 'dev0', stage); c.style.cssText = 'left:' + b[0] + 'px;top:' + b[1] + 'px;width:' + b[2] + 'px;height:' + b[3] + 'px'; const n = lcd(stage, b[0] + b[2] / 2, b[1] + b[3] / 2, b[2] * .7, Math.min(b[3] * .55, b[2] * .5), 74, 'background:#B9C7B2'); if (unit) { const u = el('div', 'lcdu', stage, unit); u.style.cssText = 'left:' + n.style.left + ';width:' + n.style.width + ';top:' + (parseFloat(n.style.top) + parseFloat(n.style.height) - 52) + 'px'; } return n; }
        const ph = ui.photo(p, b); ph.wrap.classList.add('live');      /* its photograph alone would show another reading */
        const w = b[2] * zoom / (L.w / 100), h = w * p.h / p.w, x = b[0] + b[2] / 2 - w * L.x / 100, y = b[1] + b[3] / 2 - h * L.y / 100;
        const X = Math.min(b[0], Math.max(b[0] + b[2] - w, x)), Y = Math.min(b[1], Math.max(b[1] + b[3] - h, y));
        ph.im.style.cssText = 'left:' + (X - b[0]) + 'px;top:' + (Y - b[1]) + 'px;width:' + w + 'px;height:' + h + 'px';
        return lcd(stage, X + w * L.x / 100, Y + h * L.y / 100, w * L.w / 100, h * L.h / 100, h * L.h / 100 * .62, 'background:' + L.bg + ';transform:rotate(' + (L.rot || 0) + 'deg) skewX(' + (L.skew || 0) + 'deg)');
      }
    };
    engine = e.make(ui, task.data) || {};
    if (window.GBZoom && stage.querySelector('.photo.hit')) {
      const s = el('button', 'b-see', foot, '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 5h6v2H8.4l3.3 3.3-1.4 1.4L7 8.4V11H5zm14 14h-6v-2h2.6l-3.3-3.3 1.4-1.4 3.3 3.3V13h2z"/></svg>');
      s.title = 'Show the picture full screen'; s.setAttribute('aria-label', s.title); s.onclick = () => see(stage.querySelector('.photo.hit'));
    }
    help.onclick = () => { if (!ended && engine.hint) { engine.hint(); } };
    frames.add(tk); P.now = { engine, ui, task, tk };
    fit(tk);
    return engine;
  }
  /* the question inside a set: gb_task.js asks the group for its answer, checks it and reports it like any other */
  const M = window.GB_MECH = window.GB_MECH || {};
  M.play = function (box, api) {
    const t = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(box.getAttribute('data-play')), (c) => c.charCodeAt(0))));
    let ok = null, said = '', picks = [];
    t.later = api.later; t.id = api.id;
    /* over the page and closed to it: no style or script of the page reaches the frame. It shows while its question does */
    const host = el('div', 'gbp', document.body), dock = document.getElementById('go'), scr = box.closest('.scr'), sh = host.attachShadow({ mode: 'open' });
    let begun = false, ready = 0; host.hidden = true;
    const sheets = [CSS].concat([...document.querySelectorAll('link[rel=stylesheet]')].map((n) => n.href).filter((h) => /\/(n2d|kit)\.css/.test(h)));
    sheets.forEach((h) => { const n = el('link', '', sh); n.rel = 'stylesheet'; n.onload = n.onerror = () => { ready++; turn(); }; n.href = h; });
    const root = el('div', 'gbroot', sh);
    const bar = document.getElementById('teamBar');              /* a team's bar stays in sight, above the frame */
    if (bar) { new MutationObserver(turn).observe(bar, { attributes: true, childList: true, subtree: true }); }
    function turn() { host.hidden = !scr.classList.contains('on'); if (host.hidden || ready < sheets.length) { return; } if (bar) { window.scrollTo(0, 0); host.style.top = Math.max(0, bar.getBoundingClientRect().bottom) + 'px'; } if (!begun) { begun = true; start(); } else { root.querySelectorAll('.tk').forEach(fit); } }
    new MutationObserver(turn).observe(scr, { attributes: true, attributeFilter: ['class'] }); turn();
    function start() {
      const all = document.querySelectorAll('.scr[data-script]'), i = [...all].indexOf(scr);
      t.place = all.length > 1 ? 'Question ' + (i + 1) + ' of ' + all.length : '';
      mount(root, t, { done(good, words, picked) { ok = good; said = words; picks = picked; api.changed(); api.check(); }, next: () => ({ w: dock ? dock.textContent.trim() : 'Next', go: () => { host.hidden = true; if (dock) { dock.click(); } } }) });
    }
    return { answered: () => ok !== null, touched: () => ok !== null, right: () => ok === true, show() {}, lock() {}, said: () => ({ a: said, c: t.right || '' }), keys: () => picks, word: () => 'Check' };
  };
}());

(function () {
  'use strict';
  const P = window.GBPlay, el = P.el, svg = P.svg;
  const wait = (ui, t) => new Promise((r) => ui.after(t, r));
  const INK = '#F3F8FD', DIM = '#A2B7CF', NAVY = '#0A2463', BLUE = '#53A7DB';
  const label = (g, x, y, t, o) => svg('text', Object.assign({ x, y, 'text-anchor': 'middle', 'font-size': 18, 'font-weight': 700, fill: INK }, o || {}), g, t);

  /* a round gauge on an svg group; set(v) moves the needle */
  P.dial = function (g, x, y, r, max, red, unit, name) {
    const ang = (v) => (-120 + 240 * Math.max(0, Math.min(max, v)) / max - 90) * Math.PI / 180;
    const at = (v, k) => [x + r * k * Math.cos(ang(v)), y + r * k * Math.sin(ang(v))];
    svg('circle', { cx: x, cy: y, r, fill: '#fff', stroke: DIM, 'stroke-width': 4 }, g);
    if (red != null) { const a = at(red, .86), b = at(max, .86); svg('path', { d: 'M' + a + ' A' + r * .86 + ' ' + r * .86 + ' 0 ' + (240 * (max - red) / max > 180 ? 1 : 0) + ' 1 ' + b, fill: 'none', stroke: '#FF3B30', 'stroke-width': r * .13 }, g); }
    for (let i = 0; i <= 8; i++) { const v = max * i / 8, a = at(v, .94), b = at(v, i % 2 ? .84 : .76); svg('line', { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: '#011111', 'stroke-width': 2.5 }, g); if (i % 2 === 0) { const t = at(v, .58); label(g, t[0], t[1] + 6, String(+v.toFixed(1)), { fill: '#41556A', 'font-size': 16, 'font-weight': 600 }); } }
    const n = svg('line', { x1: x, y1: y, stroke: '#011111', 'stroke-width': 5, 'stroke-linecap': 'round' }, g);
    svg('circle', { cx: x, cy: y, r: 8, fill: '#011111' }, g);
    if (name) { label(g, x, y - r - 14, name); }
    const val = label(g, x, y + r * .62, '', { fill: NAVY, 'font-size': 20, 'font-weight': 800 });
    return (v, words) => { const p = at(v, .8); n.setAttribute('x2', p[0]); n.setAttribute('y2', p[1]); val.textContent = words || (v.toFixed(1) + ' ' + unit); val.setAttribute('font-size', val.textContent.length > 7 ? 17 : 21); val.setAttribute('fill', red != null && v >= red ? '#B4453A' : NAVY); };
  };

  /* ================================================================ 1 system: operate it and it answers */
  P.engine('system', { name: 'Operate the system', varies: true }, (ui, d) => {
    ui.stage.classList.add('dark');
    const s = svg('svg', { viewBox: '0 0 952 708', class: d.medium }, ui.stage);
    const by = {}, lines = [], gates = {};
    d.parts.forEach((p) => { by[p.id] = Object.assign({}, p, p.gate ? { on: p.on !== false } : {}); });
    const flt = d.fault ? P.pick(d.fault.among) : null;
    const st = { flow: d.flow ? d.flow.max : 0, p: 0, spike: 0, bad: '', sick: flt ? [flt] : [], left: d.fault && d.fault.spread || 0, touched: 0 };
    d.links.forEach((k) => {
      const g = svg('g', {}, s), a = by[k[0]], b = by[k[1]], pts = [[a.x, a.y]].concat(k[2] || [], [[b.x, b.y]]).map((q) => q.join(' ')).join(' L');
      svg('path', { class: 'lk', d: 'M' + pts }, g); svg('path', { class: 'lk2', d: 'M' + pts }, g); lines.push({ g, a: k[0], b: k[1] });
    });
    const draw = {
      tank(p, g) {
        svg('rect', { x: p.x - p.w / 2, y: p.y - p.h + 40, width: p.w, height: p.h, rx: p.round == null ? 26 : p.round, fill: '#0C1E3A', stroke: DIM, 'stroke-width': 4 }, g);
        p.lv = svg('rect', { x: p.x - p.w / 2 + 5, width: p.w - 10, fill: BLUE, opacity: .75, rx: 14 }, g);
        label(g, p.x, p.y - p.h + 24, p.label);
      },
      bus(p, g) { svg('rect', { x: p.x - p.w / 2, y: p.y - 8, width: p.w, height: 16, fill: '#A2B7CF' }, g); label(g, p.x - p.w / 2, p.y - 22, p.label, { 'text-anchor': 'start' }); },
      gen(p, g) { svg('circle', { cx: p.x, cy: p.y, r: 40, fill: '#0A182E', stroke: INK, 'stroke-width': 5 }, g); label(g, p.x, p.y + 10, 'G ~', { 'font-size': 28, 'font-weight': 800 }); label(g, p.x + 58, p.y + 6, p.label, { 'text-anchor': 'start' }); },
      thing(p, g) {
        const w = p.w || 150, h = p.h || 104;
        p.im = svg('image', { href: p.photo, x: p.x - w / 2, y: p.y - 6, width: w, height: h, preserveAspectRatio: 'xMidYMid slice' }, g); p.note = svg('g', { visibility: 'hidden' }, g); svg('rect', { x: p.x - w / 2, y: p.y - 6, width: w, height: h, fill: '#8E1B14' }, p.note); label(p.note, p.x, p.y + h * .36, 'YOUR FILES', { 'font-size': 20 }); label(p.note, p.x, p.y + h * .36 + 24, 'ARE LOCKED', { 'font-size': 20 }); label(p.note, p.x, p.y + h * .36 + 50, 'Pay 0.5 BTC', { 'font-size': 16, 'font-weight': 500 });
        p.fr = svg('rect', { x: p.x - w / 2, y: p.y - 6, width: w, height: h, fill: 'none', stroke: DIM, 'stroke-width': 3 }, g);
        if (p.src) { label(g, p.x + w / 2 + 18, p.y + h / 2, p.label, { 'text-anchor': 'start' }); p.tx = svg('text', {}); } else { label(g, p.x, p.y + h + 18, p.label, { 'font-size': 17 }); p.tx = label(g, p.x, p.y + h + 40, '', { 'font-size': 16, 'font-weight': 650, fill: DIM }); }
      },
      valve(p, g) { p.sym = svg('path', { d: `M${p.x - 32} ${p.y - 24}L${p.x} ${p.y}L${p.x - 32} ${p.y + 24}Z M${p.x + 32} ${p.y - 24}L${p.x} ${p.y}L${p.x + 32} ${p.y + 24}Z`, stroke: INK, 'stroke-width': 4 }, g); },
      pump(p, g) { svg('circle', { cx: p.x, cy: p.y, r: 38, fill: '#0A182E', stroke: INK, 'stroke-width': 5 }, g); p.sym = svg('path', { d: `M${p.x - 15} ${p.y - 22}L${p.x + 24} ${p.y}L${p.x - 15} ${p.y + 22}Z`, stroke: 'none' }, g); },
      switch(p, g) { svg('rect', { x: p.x - 26, y: p.y - 34, width: 52, height: 68, fill: '#0A182E' }, g); [-28, 28].forEach((k) => svg('circle', { cx: p.x, cy: p.y + k, r: 7, fill: INK }, g)); p.arm = svg('line', { x1: p.x, y1: p.y + 28, stroke: INK, 'stroke-width': 7, 'stroke-linecap': 'round' }, g); }
    };
    d.parts.forEach((q) => {
      const p = by[q.id], g = svg('g', q.gate ? { class: 'hit gt' } : {}, s); p.g = g;
      if (q.gate) { svg('rect', { class: 'ring0', x: p.x - 48, y: p.y - 62, width: 96, height: 124 }, g); }
      draw[p.t](p, g);
      if (q.gate) {
        gates[p.id] = p;
        const side = p.t === 'switch';
        if (p.label) { label(g, side ? p.x + 40 : p.x, side ? p.y - 4 : p.y - 50, p.label, side ? { 'text-anchor': 'start', 'font-size': 16 } : {}); }
        p.word = label(g, side ? p.x + 40 : p.x, side ? p.y + 18 : p.y + 58, '', side ? { 'text-anchor': 'start', 'font-size': 16 } : { 'font-size': 17 });
        g.addEventListener('click', () => flip(p));
      }
    });
    const needle = d.gauge ? P.dial(svg('g', { id: 'dial' }, s), d.gauge.x, d.gauge.y, d.gauge.r || 86, d.gauge.max, d.gauge.red, d.gauge.unit, d.gauge.label) : null;
    const flowT = d.flow ? [label(s, d.flow.x, d.flow.y, d.flow.label, { fill: DIM, 'font-size': 17 }), label(s, d.flow.x, d.flow.y + 40, '', { 'font-size': 36, 'font-weight': 800 })] : null;

    function live() {
      const seen = new Set(d.parts.filter((p) => p.src).map((p) => p.id)), q = [...seen];
      while (q.length) { const a = q.pop(); if (by[a].gate && by[a].t !== 'pump' && !by[a].on) { continue; } d.links.forEach((k) => { const b = k[0] === a ? k[1] : k[1] === a ? k[0] : null; if (b && !seen.has(b)) { seen.add(b); q.push(b); } }); }
      return seen;
    }
    function shut(id) { return by[id].gate && !by[id].on; }
    function paint() {
      const L = live(), running = d.flow ? st.flow > 5 : true;
      lines.forEach((k) => { const on = L.has(k.a) && L.has(k.b) && !(shut(k.a) && shut(k.b)) && !(shut(k.a) && !up(k.a, k.b, L)) && !(shut(k.b) && !up(k.b, k.a, L)); k.g.setAttribute('class', on && running ? 'live' : ''); });
      d.parts.forEach((q) => {
        const p = by[q.id];
        if (p.t === 'thing') { const on = L.has(p.id), sick = d.medium === 'data' && st.sick.includes(p.id); p.im.setAttribute('opacity', on || sick ? 1 : .3); p.note.setAttribute('visibility', sick ? 'visible' : 'hidden'); p.fr.setAttribute('stroke', on ? DIM : '#35507F'); p.tx.textContent = on ? (p.vital ? 'Must stay on' : 'On') : 'Off'; p.tx.setAttribute('fill', p.vital ? '#E9A51E' : DIM); }
        if (p.sym) { p.sym.setAttribute('fill', p.on ? (p.t === 'pump' ? '#4FD6A0' : '#0A182E') : (p.t === 'pump' ? '#71879F' : INK)); }
        if (p.arm) { p.arm.setAttribute('x2', p.on ? p.x : p.x - 26); p.arm.setAttribute('y2', p.on ? p.y - 28 : p.y - 20); }
        if (p.word) { const w = p.words || ['On', 'Off']; p.word.textContent = p.on ? w[0] : w[1]; p.word.setAttribute('fill', p.on ? '#4FD6A0' : '#FF8C82'); }
        if (p.lv) { const f = Math.max(.04, Math.min(.92, p.level)); p.lv.setAttribute('y', p.y + 35 - (p.h - 10) * f); p.lv.setAttribute('height', (p.h - 10) * f); }
      });
      if (d.fault && needle) { const on = L.has(flt); needle(on ? d.gauge.sick : d.gauge.well, on ? d.gauge.sickW : d.gauge.wellW); }
      if (flowT) { flowT[1].textContent = Math.round(st.flow) + ' ' + d.flow.unit; }
      return L;
    }
    function up(gate, from, L) { const k = d.links.filter((x) => x.includes(gate)).map((x) => x[0] === gate ? x[1] : x[0]); return L.has(from) && (k.length < 2 || k[0] === from || d.parts.findIndex((p) => p.id === from) < d.parts.findIndex((p) => p.id === gate)); }
    function fail(words) { if (st.bad) { return; } st.bad = words; ui.msg(words, 'bad'); ui.after(1700, () => ui.done(false, { head: d.end.badHead, what: words, said: words })); }
    function flip(p) {
      if (ui.ended() || st.bad) { return; }
      const was = st.flow; p.on = !p.on; st.touched++; ui.step(1);
      const L = paint();
      if (d.surge && !p.on && d.surge.gates.includes(p.id) && was > d.surge.limit) { st.flow = 0; st.spike = d.gauge.max * (.55 + .4 * was / d.flow.max); s.querySelector('#dial').classList.add('shake'); fail(p.label + ' shut with ' + Math.round(was) + ' ' + d.flow.unit + ' still flowing. ' + d.surge.say); }
      const lost = d.parts.find((x) => x.vital && !L.has(x.id)); if (lost) { fail(lost.label + ' ' + (d.lost || 'lost its supply') + '. ' + lost.vital); return; }
      if (!st.bad) { ui.msg(p.label + ': ' + (p.on ? (p.words || ['on'])[0] : (p.words || ['', 'off'])[1]).toLowerCase() + '.'); }
      ready();
    }
    function ready() {
      if (d.goal) { const left = Object.keys(d.goal).filter((k) => by[k].on !== d.goal[k]); if (left.length) { ui.go(d.end.need); } else { ui.step(2); ui.go(d.end.button, () => ui.done(true, { head: d.end.head, what: d.end.good, said: d.end.good })); } } else if (d.fault) {
        ui.go(d.end.button, () => {
          const L = live(), still = st.sick.filter((x) => L.has(x)), off = d.parts.filter((x) => x.t === 'thing' && !st.sick.includes(x.id) && !L.has(x.id));
          if (still.length) { fail(d.end.still.replace('%', still.map((x) => by[x].label).join(', '))); } else if (off.length) { ui.msg(off.map((x) => x.label).join(' and ') + (off.length > 1 ? ' are' : ' is') + ' healthy but still off. Switch back on what is not at fault.', 'bad'); } else { ui.done(true, { head: d.end.head, what: d.end.good.replace('%', st.sick.map((x) => by[x].label).join(' and ')), said: d.end.good.replace('%', st.sick.map((x) => by[x].label).join(' and ')) }); }
        });
      }
    }
    ui.steps(d.steps); ui.msg(d.start); paint(); ready();
    if (d.flow) {
      ui.every(120, () => {
        if (ui.ended()) { return; }
        const open = live().has(d.flow.sink), pump = by[d.flow.pump];
        if (pump.on && open) { st.flow = Math.min(d.flow.max, st.flow + d.flow.max / 14); } else if (!pump.on) { st.flow = Math.max(0, st.flow - d.flow.max / 26); } else { st.flow = 0; }
        const base = pump.on ? (open ? d.gauge.run * (.4 + .6 * st.flow / d.flow.max) : d.gauge.red * .98) : d.gauge.run * .35 * st.flow / d.flow.max;
        if (st.spike > base) { st.p = st.spike; st.spike -= d.gauge.max * .02; } else { st.p += (base - st.p) * .3; }
        needle(st.p); by[d.flow.from].level -= st.flow / d.flow.max * .0004; by[d.flow.sink].level += st.flow / d.flow.max * .0004; paint();
        if (st.touched && !pump.on && !st.bad) { ui.msg(st.flow > d.surge.limit ? 'Pump stopped. The flow is still falling: ' + Math.round(st.flow) + ' ' + d.flow.unit + '.' : 'The flow has stopped.', st.flow > d.surge.limit ? '' : 'good'); }
      });
    }
    if (d.fault && d.fault.spread) {
      ui.every(1000, () => {
        if (ui.ended() || st.bad) { ui.count(''); return; }
        const L = live(), src = st.sick.some((x) => L.has(x));
        if (!src) { ui.count('Spread stopped'); return; }
        st.left--; ui.count('Next device in ' + st.left + ' s');
        if (st.left <= 0) { const n = d.fault.order.find((x) => !st.sick.includes(x) && L.has(x)); if (n) { st.sick.push(n); paint(); if (by[n].fatal) { fail(by[n].label + ' is encrypted. ' + by[n].fatal); } else { ui.msg(by[n].label + ' is infected too.', 'bad'); } } st.left = d.fault.spread; }
      });
    }
    return {
      hint() { const g = Object.values(gates)[0]; ui.ringOn(d.hintOn ? by[d.hintOn].g : g.g, d.hint); },
      async play(right) {
        if (d.goal) { if (right) { flip(by[d.flow.pump]); for (let i = 0; i < 400 && (i < 4 || st.flow > d.surge.limit * .3); i++) { await wait(ui, 300); } d.surge.gates.forEach((g) => flip(by[g])); await wait(ui, 300); ui.stage.closest('.tk').querySelector('.go').click(); } else { flip(by[d.surge.gates[0]]); await wait(ui, 2200); } } else if (right) { flip(by[d.fault.gate[flt]]); await wait(ui, 200); ui.stage.closest('.tk').querySelector('.go').click(); } else { const v = d.parts.find((x) => x.vital); flip(by[d.fault.gate[v.id]]); await wait(ui, 2200); }
      }
    };
  });

  /* ================================================================ 2 instrument: a real one that moves before it settles */
  P.engine('instrument', { name: 'Read the instrument', varies: true }, (ui, d) => {
    ui.stage.style.background = d.ground || '#fff';
    const lcd = ui.device(d.photo, d.lcd, [0, 0, 540, 708], .34, Math.max(...d.rounds.map((r) => Math.max(...r.gen.map((x) => x.toFixed(d.dec).length)))), d.unit);
    const side = el('div', 'side', ui.stage); side.style.width = '412px';
    const log = []; let n = -1, now, t, r, taken;
    const bandOf = (v, b) => b.findIndex((x) => v <= x.to);
    function next() {
      n++; r = d.rounds[n]; t = 0; taken = null; now = P.between(r.gen[0], r.gen[1], d.dec); r.true = now;
      ui.step(0); ui.count('Test ' + (n + 1) + ' of ' + d.rounds.length); side.innerHTML = '';
      el('h3', '', side, r.place); el('p', '', side, r.ask); el('div', 'took', side, '');
      ui.msg('Watch the display.'); ui.go('Take the reading', take);
    }
    function shown() { const k = 1 - Math.exp(-t / (d.settle || 1.5)); const v = r.true * k; return t > (d.settle || 1.5) * 4.6 ? r.true : +(v + (Math.random() - .5) * r.true * .05 * (1 - k)).toFixed(d.dec); }
    function take() {
      const v = shown(), early = Math.abs(v - r.true) > Math.max(d.tol, Math.pow(10, -d.dec) / 2);
      taken = r.true; side.querySelector('.took').textContent = v + ' ' + d.unit; ui.step(1);
      log.push({ early, v, r });
      if (early) { ui.msg('Too soon: the number was still moving. It settled at ' + r.true + ' ' + d.unit + '.', 'bad'); side.querySelector('.took').textContent = r.true + ' ' + d.unit; } else { ui.msg('Steady reading taken.', 'good'); }
      const right = bandOf(r.true, r.bands);
      el('p', '', side, d.askDo); r.bands.forEach((b, i) => { const x = el('button', 'tap', side, b.act); x.dataset.right = i === right ? 1 : 0; x.onclick = () => decide(i === right, i, right); });
      ui.go('Choose what you do');
    }
    function decide(ok, i, right) {
      const g = log[log.length - 1]; g.ok = ok; g.said = r.bands[i].act; g.right = r.bands[right];
      side.querySelectorAll('.tap').forEach((x, k) => { x.disabled = true; x.classList.add(k === right && (ok || ui.open()) ? 'y' : k === i ? 'n' : 'off'); });
      ui.msg(ok ? 'Right. ' + r.bands[right].why : ui.open() ? 'Not right. ' + r.bands[right].why : 'Not right.', ok ? 'good' : 'bad'); ui.step(2);
      ui.go(n + 1 < d.rounds.length ? 'Next test' : 'See the result', () => {
        if (n + 1 < d.rounds.length) { next(); return; }
        const all = log.every((x) => x.ok && !x.early);
        ui.done(all, { head: all ? 'Every reading judged right' : 'Not every reading was judged right', list: log.map((x) => ({ ok: x.ok && !x.early, w: x.r.place + ': ' + x.r.true + ' ' + d.unit + '. ' + (x.early ? 'Read too soon.' : x.ok ? x.right.act + '.' : 'Should be: ' + x.right.act.toLowerCase() + '.'), s: x.r.place + ': ' + (x.early ? 'read too soon.' : x.ok ? 'right.' : 'you chose “' + x.said + '”.') })), said: log.map((x) => x.r.place + ' ' + x.r.true + ' ' + d.unit + ': ' + x.said).join('; ')});
      });
    }
    ui.steps(d.steps); next();
    ui.every(180, () => { if (!ui.ended()) { t += .18; } lcd.textContent = (taken != null ? taken : shown()).toFixed(d.dec); });
    return {
      hint() { if (taken == null) { ui.ringOn(lcd, 'Wait here until the number stops'); } else { ui.ringOn(side.querySelector('.tap'), 'Choose what the reading means'); } },
      async play(right) { for (let i = 0; i < d.rounds.length; i++) { if (right) { while (t <= (d.settle || 1.5) * 4.7) { await wait(ui, 200); } } take(); await wait(ui, 60); const b = side.querySelectorAll('.tap'); [...b].find((x) => +x.dataset.right === (right ? 1 : 0)).click(); await wait(ui, 60); ui.stage.closest('.tk').querySelector('.go').click(); await wait(ui, 60); } }
    };
  });

  /* a drifting plume over a photo: cloud, smoke or none */
  P.plume = function (ui, at, tint) {
    const cv = el('canvas', 'fx', ui.stage); cv.width = 952; cv.height = 708; const c = cv.getContext('2d'); let size = 0, want = 0, ps = [];
    ui.frame((dt) => {
      size += (want - size) * Math.min(1, dt * 1.2); c.clearRect(0, 0, 952, 708);
      if (size > .02 && ps.length < 70 && Math.random() < .7) { ps.push({ x: at[0], y: at[1], a: 0, s: Math.random(), v: .5 + Math.random() }); }
      ps.forEach((p) => { p.a += dt * .28; const r = (16 + 150 * p.a) * size * (.6 + p.s * .7), x = p.x + 230 * p.a * p.v * (at[2] || 1), y = p.y + (at[3] || 0) * 150 * p.a + Math.sin(p.a * 6 + p.s * 9) * 9; if (r < 1) { return; } const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, 'rgba(' + tint + ',' + .42 * (1 - p.a) + ')'); g.addColorStop(1, 'rgba(' + tint + ',0)'); c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); });
      ps = ps.filter((p) => p.a < 1);
    });
    return (v) => { want = v; };
  };

  /* ================================================================ 3 incident: every choice changes what happens next */
  P.engine('incident', { name: 'Incident with consequences', varies: false }, (ui, d) => {
    ui.stage.classList.add('dark');
    ui.photo(d.photo);
    const puff = d.plume ? P.plume(ui, d.plume.at, d.plume.tint) : () => {};
    el('div', 'scrim', ui.stage);
    const gs = el('div', 'gauges', ui.stage), m = {}, bars = {};
    d.meters.forEach((x) => { m[x.id] = x.v; const g = el('div', '', gs, x.label + '<i><b></b></i>'); bars[x.id] = g.querySelector('b'); });
    const tell = el('div', 'tell', ui.stage), path = []; let at = null, clock = 0, off = null;
    function meters(dl) { d.meters.forEach((x) => { m[x.id] = Math.max(0, Math.min(100, m[x.id] + ((dl || {})[x.id] || 0))); bars[x.id].style.width = m[x.id] + '%'; bars[x.id].className = (x.good === 'low' ? m[x.id] > 55 : m[x.id] < 45) ? 'bad' : ''; }); if (d.plume) { puff(m[d.plume.by] / 100 * 1.5); } }
    function go(id) {
      at = d.nodes[id]; if (off) { off(); off = null; }
      tell.innerHTML = '<time>' + at.t + '</time><p>' + at.say + '</p>'; const row = el('div', 'row', tell);
      P.shuffle(at.does).forEach((c) => { const b = el('button', 'tap', row, c.w); b.dataset.best = c.best ? 1 : 0; b.onclick = () => choose(c); });
      ui.count('Decision ' + (path.length + 1)); ui.go('Tap one of the choices');
      if (at.clock) { clock = at.clock; off = ui.every(1000, () => { if (ui.ended()) { return; } clock--; ui.msg('Decide: ' + clock + ' s', clock < 6 ? 'bad' : ''); if (clock <= 0) { choose({ w: 'Nothing was decided in time', d: at.late.d, then: at.late.then, to: at.late.to }); } }); } else { ui.msg(''); }
    }
    function choose(c) {
      if (off) { off(); off = null; } ui.pick(c.k);
      const best = at.does.find((x) => x.best); path.push({ said: c.w, best: best.w, ok: !!c.best, then: c.then, t: at.t }); meters(c.d);
      tell.innerHTML = '<time>What happened</time><p>' + c.then + '</p>'; ui.msg('');
      ui.go(c.to ? 'What next?' : 'See how it ended', () => { if (c.to) { go(c.to); } else { end(); } });
    }
    function end() {
      const good = path.every((x) => x.ok), told = good || ui.open(), p = el('div', 'path', ui.stage, '<h3>Your decisions, and what ' + (told ? 'a trained team does' : 'they caused') + '</h3><table><tr><th>You decided</th><th>What it caused</th>' + (told ? '<th>Trained team</th>' : '') + '</tr>' + path.map((x) => '<tr><td class="' + (x.ok ? 'y' : 'n') + '">' + (x.ok ? '✓ ' : '✗ ') + x.said + '</td><td>' + x.then + '</td>' + (told ? '<td>' + (x.ok ? 'The same' : x.best) + '</td>' : '') + '</tr>').join('') + '</table>');
      p.setAttribute('tabindex', '0'); ui.done(good, { what: good ? '' : path.filter((x) => !x.ok).length + ' of ' + path.length + ' decisions made it worse. They are marked red.', said: path.map((x) => x.said).join('; ') });
    }
    ui.steps(d.steps || ['Read what is happening', 'Decide what you do', 'See what it causes']); ui.step(1); meters(); go(d.first);
    return { hint() { ui.ringOn(tell.querySelector('.row'), 'Pick what you would really do'); }, async play(right) { for (let i = 0; i < 9 && !ui.ended(); i++) { const b = [...tell.querySelectorAll('.tap')].find((x) => +x.dataset.best === (right ? 1 : 0)); if (b) { b.click(); } await wait(ui, 80); const g = ui.stage.closest('.tk').querySelector('.go'); if (!g.disabled) { g.click(); } await wait(ui, 80); } } };
  });

  /* ================================================================ 4 inspect: look closer, judge what you see */
  P.engine('inspect', { name: 'Inspect the scene', varies: false }, (ui, d) => {
    ui.stage.classList.add('dark');
    const ph = ui.photo(d.photo), said = {}; let box = null;
    const rect = (a) => { const p = ph.at(a.at[0], a.at[1]); return [p[0], p[1], a.at[2] * ph.sx, a.at[3] * ph.sy]; };
    function close() { if (box) { box.forEach((n) => n.remove()); box = null; } }
    function look(x, y) {
      close(); const a = d.areas.find((q) => { const r = rect(q); return x > r[0] - 14 && x < r[0] + r[2] + 14 && y > r[1] - 14 && y < r[1] + r[3] + 14; });
      const lx = x < 476 ? Math.min(590, x + 90) : Math.max(24, x - 420), ly = Math.max(16, Math.min(210, y - 230)), z = 2.5;
      const lens = el('div', 'lens', ui.stage); lens.style.left = lx + 'px'; lens.style.top = ly + 'px';
      const im = el('img', '', lens); im.src = d.photo.src; const s = ph.im.style, r = a ? rect(a) : null, cx = r ? r[0] + r[2] / 2 : x, cy = r ? r[1] + r[3] / 2 : y;
      im.style.cssText = 'width:' + parseFloat(s.width) * z + 'px;height:' + parseFloat(s.height) * z + 'px;left:' + (159 - (cx - parseFloat(s.left)) * z) + 'px;top:' + (159 - (cy - parseFloat(s.top)) * z) + 'px';
      const j = el('div', 'judge', ui.stage, '<b>' + (a ? a.name : 'Nothing to judge here') + '</b>'); j.style.left = lx + 'px'; j.style.top = (ly + 342) + 'px'; box = [lens, j];
      if (a) { ui.step(1); [['Wrong', 1], ['Fine', 0]].forEach((o) => { const b = el('button', 'tap', j, o[0]); b.onclick = (e) => { e.stopPropagation(); judge(a, o[1]); }; }); } else { ui.msg('Look at another place.'); }
    }
    function judge(a, w) { said[a.name] = w; close(); mark(a, w ? 'Wrong' : 'Fine', ''); ui.step(0); const n = Object.keys(said).length; ui.count(n + (n === 1 ? ' thing' : ' things') + ' judged'); ui.msg('Judged: ' + a.name + '.'); if (n >= 2) { ui.go('I have seen everything', end); } }
    function mark(a, w, c) { const old = ui.stage.querySelector('[data-a="' + a.name + '"]'); if (old) { old.remove(); } const r = rect(a), m = el('div', 'seen ' + c, ui.stage, '<span>' + w + '</span>'); m.dataset.a = a.name; m.style.cssText = 'left:' + r[0] + 'px;top:' + r[1] + 'px;width:' + r[2] + 'px;height:' + r[3] + 'px;pointer-events:none'; ui.keep(m.firstChild); }
    function end() {
      tip.remove(); close(); let ok = true; const list = d.areas.map((a) => { const s = said[a.name], good = a.wrong ? s === 1 : s !== 1; if (!good) { ok = false; } if ((a.wrong || s === 1) && (good || ui.open() || s != null)) { mark(a, good ? '✓ Found' : s == null ? '✗ Missed' : a.wrong ? '✗ You said fine' : '✗ Nothing wrong here', good ? 'y' : 'n'); } return a.wrong || !good ? { ok: good, w: a.name + (a.why ? ': ' + a.why : ''), s: good || s != null ? a.name : null } : null; }).filter(Boolean);
      ui.done(ok, { head: ok ? 'You found everything' : 'Something was missed or misjudged', list, said: d.areas.filter((a) => said[a.name] === 1).map((a) => a.name).join('; ') });
    }
    ph.wrap.classList.add('hit'); const tip = el('p', 'tip', ui.stage, 'Tap anything on the picture to look closer');
    ph.wrap.addEventListener('click', (e) => { tip.remove(); const k = ui.stage.getBoundingClientRect(), z = k.width / 952; look((e.clientX - k.left) / z, (e.clientY - k.top) / z); });
    ui.steps(['Tap a place to look closer', 'Judge it: wrong or fine', 'Finish when you have seen everything']); ui.msg('Nobody tells you how many there are.'); ui.go('Judge at least 2 things');
    return { hint() { ui.ring(...rect(d.areas.find((a) => !a.wrong)), 'Tap here to look closer'); }, async play(right) { d.areas.forEach((a) => { if (right || !a.wrong) { judge(a, a.wrong && right ? 1 : 0); } }); if (!right) { judge(d.areas[0], d.areas[0].wrong ? 0 : 1); } await wait(ui, 30); ui.stage.closest('.tk').querySelector('.go').click(); } };
  });

  /* ================================================================ 5 probe: find the limit by testing */
  P.engine('probe', { name: 'Find it by testing', varies: false }, (ui, d) => {
    ui.stage.classList.add('dark');
    const s = svg('svg', { viewBox: '0 0 952 708' }, ui.stage), X = (v) => 60 + 832 * (v - d.v.min) / (d.v.max - d.v.min);
    const show = P.skins[d.skin](ui, svg('g', {}, s), d); let v = d.v.start, left = d.tests, busy = false; const marks = {}, seen = [];
    const zone = (x) => d.zones.find((z) => x < z.to) || d.zones[d.zones.length - 1];
    svg('rect', { x: 60, y: 566, width: 832, height: 34, fill: '#122A52' }, s); const paintG = svg('g', {}, s), dots = svg('g', {}, s);
    for (let t = d.v.min; t <= d.v.max + 1e-9; t += d.v.tick) { svg('line', { x1: X(t), x2: X(t), y1: 600, y2: 610, stroke: DIM, 'stroke-width': 2 }, s); label(s, X(t), 632, +t.toFixed(2), { 'font-size': 16, 'font-weight': 600, fill: DIM }); }
    const cur = svg('path', { fill: INK }, s), flags = svg('g', {}, s);
    const hit = svg('rect', { x: 40, y: 540, width: 872, height: 100, fill: 'transparent', class: 'hit' }, s);
    hit.addEventListener('click', (e) => { const k = s.getBoundingClientRect(), x = (e.clientX - k.left) / k.width * 952; set(d.v.min + (x - 60) / 832 * (d.v.max - d.v.min)); });
    const st = el('div', 'step2', ui.stage); st.style.cssText = 'left:560px;top:58px;width:350px'; const mn = el('button', '', st, '−'), num = el('div', '', st), pl = el('button', '', st, '+'); mn.onclick = () => set(v - d.v.step); pl.onclick = () => set(v + d.v.step);
    const fire = el('button', 'tap dk fire', ui.stage, d.testWord); fire.style.cssText = 'left:560px;top:150px;width:350px;height:92px'; fire.onclick = test;
    const mb = d.marks.map((m, i) => { const b = el('button', 'tap dk', ui.stage, m.label); b.style.cssText = 'left:560px;top:' + (268 + i * 80) + 'px;width:350px'; b.onclick = () => { marks[m.id] = v; b.innerHTML = m.label + ': <b>' + v + ' ' + d.v.unit + '</b>'; b.classList.add('on'); flag(); }; return b; });
    function set(x) { if (busy) { return; } v = +(Math.max(d.v.min, Math.min(d.v.max, Math.round(x / d.v.step) * d.v.step))).toFixed(2); num.textContent = v + ' ' + d.v.unit; cur.setAttribute('d', `M${X(v)} 562l-13 -20h26z`); show.set(v); }
    function flag() { flags.innerHTML = ''; d.marks.forEach((m, i) => { if (marks[m.id] != null) { svg('line', { x1: X(marks[m.id]), x2: X(marks[m.id]), y1: 528, y2: 604, stroke: '#E9A51E', 'stroke-width': 5 }, flags); label(flags, X(marks[m.id]), i % 2 && Math.abs(X(marks[d.marks[0].id]) - X(marks[m.id])) < 110 ? 500 : 520, m.short, { fill: '#E9A51E', 'font-size': 17 }); } }); if (d.marks.every((m) => marks[m.id] != null)) { ui.step(2); ui.go('Check my limits', end); } }
    function test() {
      if (busy || left <= 0 || ui.ended()) { return; } busy = true; left--; const z = zone(v); seen.push(v);
      show.run(v, z, () => { busy = false; svg('circle', { cx: X(v), cy: 583, r: 9, fill: z.col }, dots); ui.msg('<b>' + v + ' ' + d.v.unit + '</b>: ' + (z.say || show.say(v))); if (seen.length >= 3) { ui.step(1); } if (!left) { fire.disabled = true; fire.classList.add('off'); } });
      ui.count(left + ' tests left');
    }
    function end() {
      let a = d.v.min; const right = d.marks.every((m) => Math.abs(marks[m.id] - m.ans) <= m.tol + 1e-9); if (right || ui.open()) { d.zones.forEach((z) => { const b = Math.min(z.to, d.v.max); svg('rect', { x: X(a), y: 566, width: X(b) - X(a), height: 34, fill: z.col, opacity: .75 }, paintG); label(s, (X(a) + X(b)) / 2, 662, z.name, { 'font-size': 17, fill: z.col }); a = b; }); }
      const r = d.marks.map((m) => ({ ok: Math.abs(marks[m.id] - m.ans) <= m.tol + 1e-9, w: m.short + ': you said ' + marks[m.id] + ', it is ' + m.ans + ' ' + d.v.unit, s: m.short + ': you said ' + marks[m.id] + ' ' + d.v.unit })), ok = r.every((x) => x.ok); ui.done(ok, { head: ok ? 'You found it' : d.marks.every((m) => Math.abs(marks[m.id] - m.ans) <= Math.max(2 * m.tol, 2 * d.v.step) + 1e-9) ? 'Close, but not the edge' : 'Not there yet', list: r, said: d.marks.map((m) => m.short + ' ' + marks[m.id] + ' ' + d.v.unit).join('; ') });
    }
    ui.steps(d.steps); ui.count(left + ' tests left'); ui.msg(d.start); ui.go('Mark ' + (d.marks.length > 1 ? 'both limits' : 'the limit')); set(v);
    return { hint() { ui.ringOn(seen.length < 3 ? fire : mb[0], seen.length < 3 ? 'Change the number above, then test' : 'Set the number, then tap to mark it'); }, async play(right) { set(d.v.start + d.v.step * 2); test(); await wait(ui, 2600); d.marks.forEach((m, i) => { set(right ? m.ans : m.ans + m.tol * 6 + d.v.step); mb[i].click(); }); await wait(ui, 50); ui.stage.closest('.tk').querySelector('.go').click(); } };
  });
  P.skins = {
    /* any limit: a lamp, the value and what the test showed */
    bench(ui, g, d) {
      svg('rect', { x: 60, y: 50, width: 450, height: 400, rx: 24, fill: '#0C1E3A', stroke: DIM, 'stroke-width': 5 }, g);
      const lamp = svg('circle', { cx: 285, cy: 190, r: 74, fill: '#0A182E', stroke: DIM, 'stroke-width': 5 }, g), v0 = label(g, 285, 330, '', { 'font-size': 40, 'font-weight': 800 }), cap = label(g, 285, 392, '', { fill: DIM, 'font-size': 20 });
      return { set(v) { v0.textContent = v + ' ' + d.v.unit; cap.textContent = ''; lamp.setAttribute('fill', '#0A182E'); }, run(v, z, done) { lamp.setAttribute('fill', '#fff'); ui.after(700, () => { lamp.setAttribute('fill', z.col); cap.textContent = z.name; done(); }); } };
    },
    /* gas and air in a closed chamber, one spark */
    flame(ui, g, d) {
      svg('rect', { x: 60, y: 50, width: 450, height: 400, rx: 24, fill: '#0C1E3A', stroke: DIM, 'stroke-width': 5 }, g);
      const dots = svg('g', {}, g), fx = svg('g', {}, g); svg('path', { d: 'M285 450V420M271 420h28', stroke: INK, 'stroke-width': 7, fill: 'none' }, g); const cap = label(g, 285, 478, '', { fill: DIM, 'font-size': 17 });
      const pos = Array.from({ length: 130 }, () => [84 + Math.random() * 402, 74 + Math.random() * 330, Math.random()]);
      const set = (v) => { dots.innerHTML = ''; const n = Math.round(130 * v / d.v.max); pos.forEach((p, i) => { svg('circle', { cx: p[0], cy: p[1], r: i < n ? 8 : 5, fill: i < n ? '#E9A51E' : '#5F82BD' }, dots); }); cap.textContent = d.caption; };
      return { set, run(v, z, done) {
        const sp = svg('path', { d: 'M285 420l-15 -26l12 3l-9 -27l30 34l-13 -2z', fill: '#fff' }, fx);
        if (z.hot) { const f = svg('circle', { cx: 285, cy: 400, r: 10, fill: '#FF8A1F' }, fx), f2 = svg('circle', { cx: 285, cy: 400, r: 4, fill: '#FFE08A' }, fx), cp = 'fc' + Date.now(); const c = svg('clipPath', { id: cp }, fx); svg('rect', { x: 63, y: 53, width: 444, height: 394, rx: 21 }, c); f.setAttribute('clip-path', 'url(#' + cp + ')'); f2.setAttribute('clip-path', 'url(#' + cp + ')'); let t = 0; ui.frame((dt) => { t += dt; const r = 420 * Math.min(1, t * 1.7); f.setAttribute('r', r); f2.setAttribute('r', r * .66); f.setAttribute('opacity', Math.max(0, 1 - Math.max(0, t - .9))); f2.setAttribute('opacity', Math.max(0, 1 - Math.max(0, t - .7))); return t < 2; }); }
        ui.after(z.hot ? 1900 : 700, () => { fx.innerHTML = ''; done(); }); sp.setAttribute('opacity', 1); ui.after(220, () => sp.remove());
      } };
    },
    /* a guessing machine: how long until a password of this length falls */
    crack(ui, g, d) {
      svg('rect', { x: 60, y: 50, width: 450, height: 400, fill: '#011111', stroke: DIM, 'stroke-width': 5 }, g);
      const pw = label(g, 285, 150, '', { 'font-size': 34, 'font-family': 'Consolas,monospace' }), gs = label(g, 285, 232, '', { 'font-size': 24, fill: '#4FD6A0', 'font-family': 'Consolas,monospace' }), big = label(g, 285, 330, '', { 'font-size': 42, 'font-weight': 800 }); label(g, 285, 428, d.caption, { fill: DIM, 'font-size': 16 });
      const secs = (n) => Math.pow(62, n) / 1e11 / 2;
      const words = (n) => { const t = secs(n); return t < 1 ? 'less than 1 second' : t < 90 ? Math.round(t) + ' seconds' : t < 5400 ? Math.round(t / 60) + ' minutes' : t < 172800 ? Math.round(t / 3600) + ' hours' : t < 6e7 ? Math.round(t / 86400) + ' days' : t < 3.2e10 ? Math.round(t / 3.156e7) + ' years' : 'thousands of years'; };
      const A = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789', any = (n) => Array.from({ length: n }, () => A[Math.floor(Math.random() * A.length)]).join('');
      return { say: (n) => 'found after ' + words(n) + '.', set(n) { pw.textContent = '•'.repeat(n); gs.textContent = ''; big.textContent = ''; }, run(n, z, done) { let t = 0; ui.frame((dt) => { t += dt; gs.textContent = any(n); return t < 1.3; }); ui.after(1500, () => { gs.textContent = ''; big.textContent = words(n); big.setAttribute('fill', z.col); done(); }); } };
    }
  };

  /* ================================================================ 6 predict: commit first, then see the real curve */
  P.engine('predict', { name: 'Predict, then see', varies: false }, (ui, d) => {
    const s = svg('svg', { viewBox: '0 0 952 708' }, ui.stage), X = (v) => 104 + 800 * (v - d.x.min) / (d.x.max - d.x.min), Y = (v) => 590 - 520 * (v - d.y.min) / (d.y.max - d.y.min);
    svg('rect', { x: 0, y: 0, width: 952, height: 708, fill: '#fff' }, s);
    for (let v = d.y.min; v <= d.y.max + 1e-9; v += d.y.tick) { svg('line', { x1: 104, x2: 904, y1: Y(v), y2: Y(v), stroke: '#D3DBE5', 'stroke-width': v === 0 ? 3 : 1 }, s); label(s, 90, Y(v) + 6, +v.toFixed(1), { 'text-anchor': 'end', fill: '#41556A', 'font-size': 17, 'font-weight': 600 }); }
    label(s, 104, 42, d.y.label, { 'text-anchor': 'start', fill: NAVY }); label(s, 904, 668, d.x.label, { 'text-anchor': 'end', fill: NAVY });
    const xs = d.at, mine = {}, real = (x) => { const c = d.real; for (let i = 1; i < c.length; i++) { if (x <= c[i][0]) { const k = (x - c[i - 1][0]) / (c[i][0] - c[i - 1][0]); return c[i - 1][1] + k * (c[i][1] - c[i - 1][1]); } } return c[c.length - 1][1]; };
    const cols = svg('g', {}, s), area = svg('path', { fill: '#E9A51E', opacity: .28 }, s), rl = svg('path', { fill: 'none', stroke: '#12805A', 'stroke-width': 7, 'stroke-linejoin': 'round' }, s), ml = svg('path', { fill: 'none', stroke: NAVY, 'stroke-width': 5, 'stroke-dasharray': '3 10', 'stroke-linecap': 'round' }, s), pts = svg('g', {}, s);
    const given = d.given || [];
    given.forEach((x) => { svg('circle', { cx: X(x), cy: Y(real(x)), r: 12, fill: '#12805A' }, s); label(s, X(x), Y(real(x)) + 38, d.givenWord, { fill: '#12805A', 'font-size': 18, stroke: '#fff', 'stroke-width': 6, 'paint-order': 'stroke' }); });
    xs.forEach((x) => { const w = Math.min(110, 800 / (xs.length + 1)); const c = svg('rect', { x: X(x) - w / 2, y: 60, width: w, height: 534, fill: '#EAF3FA', class: 'hit' }, cols); label(s, X(x), 626, x + (d.x.unit || ''), { fill: NAVY, 'font-size': 18 }); c.addEventListener('click', (e) => { const k = s.getBoundingClientRect(), y = (e.clientY - k.top) / k.height * 708; put(x, d.y.min + (590 - y) / 520 * (d.y.max - d.y.min)); }); });
    function put(x, v) { mine[x] = Math.max(d.y.min, Math.min(d.y.max, v)); pts.innerHTML = ''; const q = xs.concat(given).filter((k) => mine[k] != null || given.includes(k)).sort((a, b) => a - b); xs.forEach((k) => { if (mine[k] != null) { svg('circle', { cx: X(k), cy: Y(mine[k]), r: 14, fill: NAVY }, pts); label(pts, X(k), Y(mine[k]) + (Y(mine[k]) < 110 ? 44 : -28), mine[k].toFixed(d.y.dec), { fill: NAVY, 'font-size': 20, stroke: '#fff', 'stroke-width': 6, 'paint-order': 'stroke' }); } }); ml.setAttribute('d', 'M' + q.map((k) => X(k) + ' ' + Y(mine[k] != null ? mine[k] : real(k))).join('L')); const n = xs.filter((k) => mine[k] == null).length; ui.count(n ? n + ' columns to go' : ''); if (n) { ui.go('Tap a height in every column'); } else { ui.step(1); ui.msg('You can still move a point: tap higher or lower.'); ui.go(d.run, run); } }
    const near = (k) => Math.abs(mine[k] - real(k)) <= d.tol, held = () => !ui.open() && xs.filter(near).length < xs.length - 1;      /* a wrong guess before the debrief: the real curve is not drawn */
    function run() {
      if (held()) { ui.step(2); end(); return; }
      ui.go('Watch'); ui.msg('Committed. Now the real curve.'); ui.step(2); [...cols.children].forEach((c) => c.setAttribute('fill', '#fff')); let t = 0; const R = [];
      for (let i = 0; i <= 80; i++) { const x = d.x.min + (d.x.max - d.x.min) * i / 80; if (x >= d.real[0][0] && x <= d.real[d.real.length - 1][0]) { R.push([X(x), Y(real(x))]); } }
      ui.frame((dt) => { t = Math.min(1, t + dt / 2); rl.setAttribute('d', 'M' + R.slice(0, Math.max(2, Math.ceil(R.length * t))).map((q) => q.join(' ')).join('L')); if (t < 1) { return true; } end(); return false; });
    }
    function end() { const all = xs.concat(given).sort((a, b) => a - b), hide = held(); if (!hide) { area.setAttribute('d', 'M' + all.map((k) => X(k) + ' ' + Y(mine[k] != null ? mine[k] : real(k))).join('L') + 'L' + all.slice().reverse().map((k) => X(k) + ' ' + Y(real(k))).join('L') + 'Z'); } const r = xs.map((k) => ({ ok: near(k), w: k + (d.x.unit || '') + ': you said ' + mine[k].toFixed(d.y.dec) + ', it is ' + real(k).toFixed(d.y.dec), s: k + (d.x.unit || '') + ': you said ' + mine[k].toFixed(d.y.dec) })), good = r.filter((x) => x.ok).length, ok = good >= xs.length - 1; ui.done(ok, { head: ok ? 'You saw it coming' : 'It behaves differently', list: r, said: xs.map((k) => k + ': ' + mine[k].toFixed(d.y.dec)).join('; '), bar: hide ? 'Your guess is the dotted line.' : 'Your guess is the dotted line. The real one is green.' }); }
    ui.steps(['Tap a height in every column', 'Commit to your guess', 'Compare it with the real curve']); ui.count(xs.length + ' columns to go'); ui.msg(d.start); ui.go('Tap a height in every column');
    return { hint() { ui.ring(X(xs[0]) - 50, 250, 100, 180, 'Tap as high as you think it is'); }, async play(right) { xs.forEach((x) => put(x, right ? real(x) : real(x) > (d.y.max + d.y.min) / 2 ? d.y.min : d.y.max)); await wait(ui, 30); run(); await wait(ui, 3200); } };
  });

  /* ================================================================ 7 form: fill the real document from evidence */
  P.engine('form', { name: 'Fill the real form', varies: true }, (ui, d) => {
    ui.stage.style.background = '#D9DFE7';
    const ev = {}; d.rows.forEach((r) => { ev[r.id] = P.between(...P.pick(r.gen), r.dec); r.pass = r.ok[0] <= ev[r.id] && ev[r.id] <= r.ok[1]; });
    if (d.photo.src) { const ph = ui.photo(d.photo, [24, 24, 228, 220]); ph.wrap.style.border = '0'; }
    const box = el('div', 'lcd', ui.stage); box.style.cssText = 'left:24px;top:256px;width:228px;height:' + (d.rows.length * 58 + 26) + 'px;background:#0F1F14;color:#7BE0A0;font-size:23px;flex-direction:column;align-items:stretch;padding:12px 16px;text-align:left;justify-content:space-around';
    d.rows.forEach((r) => el('div', '', box, '<span style="display:flex;justify-content:space-between"><i style="font-style:normal">' + r.short + '</i><i style="font-style:normal">' + ev[r.id].toFixed(r.dec) + ' <small style="font-size:16px">' + r.unit + '</small></i></span>'));
    const p = el('div', 'paper', ui.stage, '<h3>' + d.paper.title + '</h3><p>' + d.paper.ref + '</p>'); p.style.cssText = 'left:270px;top:24px;width:442px';
    const tb = el('table', '', p, '<tr>' + d.paper.cols.map((c) => '<th>' + c + '</th>').join('') + '</tr>'), num = {}, yes = {}; let at = null, buf = '';
    d.rows.forEach((r) => { const tr = el('tr', '', tb, '<td><b>' + r.name + '</b><br>' + r.limit + '</td>'); const c = el('button', 'cell', el('td', 'in', tr)); num[r.id] = c; c.onclick = () => pick(r.id); const y = el('div', 'yn', el('td', '', tr)); y.parentNode.style.padding = 0; yes[r.id] = ['Yes', 'No'].map((w, i) => { const b = el('button', 'cell', y, w); b.onclick = () => { yes[r.id].v = i === 0; yes[r.id].forEach((q, k) => q.classList.toggle('on', k === i)); ready(); }; return b; }); });
    const fin = el('tr', '', tb, '<td colspan="2"><b>' + d.decide.ask + '</b></td>'), fy = el('div', 'yn', el('td', '', fin)); fy.parentNode.style.padding = 0; const f = ['Yes', 'No'].map((w, i) => { const b = el('button', 'cell', fy, w); b.onclick = () => { f.v = i === 0; f.forEach((q, k) => q.classList.toggle('on', k === i)); ready(); }; return b; });
    const keys = el('div', 'keys', ui.stage); keys.style.cssText = 'left:728px;top:24px;width:200px'; ['7', '8', '9', '4', '5', '6', '1', '2', '3', '.', '0', '←'].forEach((k) => { el('button', '', keys, k).onclick = () => type(k); });
    function pick(id) { at = id; buf = num[id].textContent; Object.keys(num).forEach((k) => num[k].classList.toggle('at', k === id)); ui.msg('Type the ' + d.rows.find((r) => r.id === id).name.toLowerCase() + ' reading.'); }
    function type(k) { if (at == null) { pick(d.rows[0].id); } buf = k === '←' ? buf.slice(0, -1) : (buf + k).slice(0, 5); num[at].textContent = buf; ready(); }
    function ready() { const n = d.rows.filter((r) => num[r.id].textContent && yes[r.id].v != null).length; ui.count(n + ' of ' + d.rows.length + ' lines filled'); ui.step(n < d.rows.length ? 0 : f.v == null ? 1 : 2); if (n === d.rows.length) { ui.msg(f.v == null ? 'Every line is filled. Now decide.' : 'Read it once more before you sign.'); } if (n === d.rows.length && f.v != null) { ui.go('Sign the ' + d.paper.word, sign); } else { ui.go(n < d.rows.length ? 'Fill every line' : 'Decide the last line'); } }
    function sign() {
      const list = d.rows.map((r) => { const a = parseFloat(num[r.id].textContent) === ev[r.id], b = yes[r.id].v === r.pass; num[r.id].classList.remove('at'); if (ui.open()) { num[r.id].classList.add(a ? 'y' : 'n'); yes[r.id][yes[r.id].v ? 0 : 1].classList.add(b ? 'y' : 'n'); } return { ok: a && b, w: r.name + (a ? b ? ': correct' : ': ' + ev[r.id].toFixed(r.dec) + ' ' + r.unit + ' is ' + (r.pass ? '' : 'not ') + 'within ' + r.limit : ': the display shows ' + ev[r.id].toFixed(r.dec)), s: r.name + (a && b ? ': correct' : a ? ': look at the limit again' : ': not what the display shows') }; });
      const safe = d.rows.every((r) => r.pass), okd = f.v === safe; f[f.v ? 0 : 1].classList.add(okd ? 'y' : 'n'); const ok = okd && list.every((x) => x.ok);
      ui.done(ok, { head: okd ? (ok ? 'You can stand behind this' : 'The decision is right, a line is not') : f.v ? 'You signed it, and one line is over its limit' : 'You refused it, and every line was within its limit', list, said: d.rows.map((r) => r.name + ' ' + num[r.id].textContent + ' ' + (yes[r.id].v ? 'within' : 'not within')).join('; ') + '; ' + d.decide.ask + ' ' + (f.v ? 'Yes' : 'No') });
    }
    ui.steps(d.steps); ui.msg(d.start); ready();
    return { hint() { ui.ringOn(num[d.rows[0].id], 'Tap a box, then type what the display shows'); }, async play(right) { d.rows.forEach((r) => { pick(r.id); num[r.id].textContent = right ? String(ev[r.id]) : '1'; yes[r.id][(r.pass === right) ? 0 : 1].click(); }); f[(d.rows.every((r) => r.pass) === right) ? 0 : 1].click(); await wait(ui, 30); ui.stage.closest('.tk').querySelector('.go').click(); } };
  });

  /* ================================================================ 8 radio: build the call, the other station acts on it */
  P.engine('radio', { name: 'Radio call', varies: false }, (ui, d) => {
    ui.stage.style.background = '#fff';
    const ph = ui.photo(d.photo, [0, 0, 952, 284]); el('div', 'scrim', ph.wrap);
    const air = el('div', 'air', ui.stage), talk = el('div', 'talk', air), wv = svg('svg', { class: 'wave', width: 220, height: 56 }, air), bars = Array.from({ length: 28 }, (_, i) => svg('rect', { x: i * 8, width: 4, fill: '#fff' }, wv)); let on = 0;
    ui.every(90, () => bars.forEach((b) => { const h = on > 0 ? 6 + Math.random() * 46 : 4; b.setAttribute('height', h); b.setAttribute('y', 28 - h / 2); })); ui.every(100, () => { on -= 100; });
    const say = (who, w) => { talk.innerHTML = '<b>' + who + '</b><p>' + w + '</p>'; on = 2600; };
    const slots = el('div', 'slots', ui.stage), log = []; let n = -1, t, got;
    function next() { n++; t = d.turns[n]; got = {}; say(t.who, t.says); slots.innerHTML = ''; t.slots.forEach((s, i) => { const r = el('div', 'r', slots, '<b>' + s.label + '</b>'), o = el('div', 'o', r); P.shuffle(s.opts.map((w, k) => ({ w, k }))).forEach((q) => { const b = el('button', 'tap', o, q.w); b.dataset.ok = q.k === 0 ? 1 : 0; b.onclick = () => { got[i] = q.k; [...o.children].forEach((x) => x.classList.toggle('on', x === b)); ready(); }; }); }); ui.count('Call ' + (n + 1) + ' of ' + d.turns.length); ui.step(0); ui.msg('Build your answer, one part per line.'); ready(); }
    function ready() { const left = t.slots.length - Object.keys(got).length; if (left) { ui.go(left + (left > 1 ? ' parts' : ' part') + ' to choose'); } else { ui.step(1); ui.go('Transmit', send); } }
    function send() {
      const bad = t.slots.findIndex((s, i) => got[i] !== 0), ok = bad < 0; say(d.me, t.slots.map((s, i) => s.opts[got[i]]).join(' ')); ui.step(2); ui.go('Listen');
      [...slots.querySelectorAll('.tap')].forEach((b) => { b.disabled = true; if (b.classList.contains('on')) { b.classList.add(b.dataset.ok === '1' ? 'y' : 'n'); } else if (b.dataset.ok === '1' && !ok && ui.open()) { b.classList.add('should'); } }); log.push({ ok, w: '<b>' + t.who + '</b>: ' + (ok ? 'understood you.' : t.slots[bad].bad[got[bad]]), a: t.slots.map((s, i) => s.opts[got[i]]).join(' ') });
      ui.after(1500, () => { say(ok ? t.who : 'What happened', ok ? t.reply : t.slots[bad].bad[got[bad]]); ui.msg(ok ? 'Understood and acted on.' : ui.open() ? 'The red part went wrong. The part to say has a green frame.' : 'The red part went wrong.', ok ? 'good' : 'bad'); ui.go(n + 1 < d.turns.length ? 'Next call' : 'See the result', () => { if (n + 1 < d.turns.length) { next(); } else { const all = log.every((x) => x.ok); ui.done(all, { head: all ? 'Every call was understood' : 'A call was misunderstood', list: log, said: log.map((x) => x.a).join(' / ') }); } }); });
    }
    ui.steps(['Read the call', 'Build your answer and transmit', 'See what the other station does']); next();
    return { hint() { ui.ringOn(slots.querySelector('.o'), 'Choose one part on each line'); }, async play(right) { for (let i = 0; i < d.turns.length; i++) { slots.querySelectorAll('.o').forEach((o) => [...o.children].find((b) => b.dataset.ok === (right ? '1' : '0')).click()); await wait(ui, 30); const g = ui.stage.closest('.tk').querySelector('.go'); g.click(); await wait(ui, 1800); g.click(); await wait(ui, 60); } } };
  });

  /* ================================================================ 9 nextstep: carry out the procedure (instead of dragging steps into order) */
  P.engine('nextstep', { name: 'Do the next step', varies: false }, (ui, d) => {
    const seen = d.photo && d.steps.length < 7; let ph = seen && ui.photo(d.photo, [0, 0, 420, 240]);
    /* the whole chain has its places from the start: what is done, the one open now, what is still to come */
    const trail = el('ol', 'trail', ui.stage); trail.style.top = seen ? '240px' : '0'; const box = el('div', 'nexts', ui.stage); let n = 0, slips = [], open = false;
    const places = d.steps.map((s, i) => el('li', '', trail, '<b>' + (i + 1) + '</b><span></span>'));
    const snug = () => { if (places.some((li) => li.scrollHeight > li.clientHeight + 1)) { trail.classList.add('tight'); } };
    /* finished: the chain takes the stage, and each step says what was tapped too soon */
    function end() {
      box.remove(); trail.classList.add('end'); trail.style.top = '0';
      if (seen) { ph.wrap.remove(); ph = ui.photo(d.photo, [592, 0, 360, 708]); trail.style.right = '360px'; }
      slips.forEach((x) => { places[x.at].className = 'n'; el('small', '', places[x.at].lastChild, 'You first tapped: ' + x.w); }); snug();
      const k = slips.length;
      ui.done(!k, { head: k ? 'Finished, but not in one clean run' : 'One clean run', what: k ? (k === 1 ? 'One step was' : k + ' of ' + d.steps.length + ' steps were') + ' not right the first time. The chain shows where.' : '', said: k ? slips.map((x) => 'Step ' + (x.at + 1) + ', first tapped: ' + x.w).join('; ') : 'in one clean run' });
    }
    function draw() { box.innerHTML = ''; el('h3', '', box, (d.ask || ['What do you do first?', 'What do you do next?'])[n ? 1 : 0]); const c = P.shuffle([d.steps[n]].concat(d.traps.filter((t, i) => (t.at == null ? Math.min(d.steps.length - 1, i) : t.at) === n).slice(0, 2), d.steps.slice(n + 1, n + 4)).slice(0, 4)); c.forEach((s) => { const b = el('button', 'tap', box, s.w); b.dataset.ok = s === d.steps[n] ? 1 : 0; b.onclick = () => tap(s, b); }); places[n].className = 'now'; ui.count('Step ' + (n + 1) + ' of ' + d.steps.length); open = false; }
    function tap(s, b) {
      if (n >= d.steps.length) { return; }
      if (s === d.steps[n]) { places[n].className = 'y'; places[n].lastChild.innerHTML = s.w; snug(); ui.msg(s.then || 'Done.', 'good'); n++; if (n < d.steps.length) { draw(); } else { ui.after(500, end); } } else { b.classList.add('n'); b.disabled = true; if (!open) { slips.push({ at: n, w: s.w }); open = true; } ui.msg(s.bad || (d.traps.includes(s) ? 'That does not belong here.' : 'Not yet. Something has to come before it.'), 'bad'); }
    }
    ui.steps(['Decide what comes next', 'Tap it, and see the result', 'Finish without a slip']); ui.msg(d.start); ui.go('Tap what comes next'); draw();
    return { hint() { ui.ringOn(box, 'Only one of these is right now'); }, async play(right) { if (!right) { [...box.querySelectorAll('.tap')].find((b) => b.dataset.ok === '0').click(); } for (let i = 0; i < d.steps.length; i++) { [...box.querySelectorAll('.tap')].find((b) => b.dataset.ok === '1').click(); await wait(ui, 20); } await wait(ui, 600); } };
  });

  /* ================================================================ 10 stream: one at a time, and it behaves (instead of dragging into groups) */
  P.engine('stream', { name: 'One at a time', varies: true }, (ui, d) => {
    ui.stage.style.background = '#fff'; const one = el('div', 'one' + (d.fx ? '' : ' words'), ui.stage), ph = d.photo ? ui.photo(d.photo, [0, 0, 952, 510]) : null, plate = ph ? el('div', 'plate', one) : one, h = el('h3', '', plate), sub = el('p', '', plate), row = el('div', 'pickrow', ui.stage), dark = ph && (ui.stage.insertBefore(ph.wrap, one), one.classList.add('over')), fx = d.fx ? P.fx[d.fx](ui, one) : null; if (!d.fx && !ph) { one.classList.add('plain'); }
    const items = P.shuffle(d.items), log = []; let n = -1, busy;
    const bs = d.into.map((w, i) => { const b = el('button', 'tap', row, w.w + (w.sub ? '<small>' + w.sub + '</small>' : '')); b.onclick = () => tap(i); return b; });
    if (!d.fx && (d.into.length > 4 || d.into.some((w) => w.w.length > 44))) { row.classList.add('rows'); one.style.height = 708 - row.offsetHeight - 48 + 'px'; if (ph) { ph.wrap.style.height = one.style.height; } }      /* long answers take the height they need */
    function next() { n++; busy = false; const q = items[n]; h.innerHTML = q.w; sub.innerHTML = q.sub || ''; one.classList.remove('long'); if (ph && plate.offsetHeight > one.clientHeight * .6) { one.classList.add('long'); } if (fx) { fx.reset(q); } bs.forEach((b) => { b.className = 'tap'; b.disabled = false; }); ui.count((n + 1) + ' of ' + items.length); ui.step(0); ui.msg(''); ui.go(d.need); }
    function tap(i) { if (busy) { return; } busy = true; const q = items[n], ok = q.a === i; ui.pick((q.k || [])[i]); bs.forEach((b, k) => { b.disabled = true; b.classList.add(k === q.a && (ok || ui.open()) ? 'y' : k === i ? 'n' : 'off'); }); if (fx) { fx.run(q); } log.push({ ok, t: q.w, c: d.into[i].w, r: q.why || d.into[q.a].w, a: q.w + ': ' + d.into[i].w }); ui.step(1); ui.msg(ok ? 'Right. ' + (q.why || '') : ui.open() ? 'No. ' + (q.why || 'It belongs to: ' + d.into[q.a].w + '.') : 'Not right. ' + (q.look || ''), ok ? 'good' : 'bad'); ui.go(n + 1 < items.length ? 'Next' : 'See the result', () => { if (n + 1 < items.length) { next(); return; } const bad = log.filter((x) => !x.ok), told = ui.open() || !bad.length; el('div', 'path', ui.stage, '<h3>What you chose</h3><table>' + log.map((x) => '<tr><td>' + x.t + '</td><td class="' + (x.ok ? 'y">✓ ' : 'n">✗ ') + x.c + '</td>' + (told ? '<td>' + (x.r === x.c ? '' : x.r) + '</td>' : '') + '</tr>').join('') + '</table>').tabIndex = 0; ui.done(!bad.length, { head: bad.length ? log.length - bad.length + ' of ' + log.length + ' right' : 'All ' + log.length + ' right', what: bad.length ? 'Every choice you made is in the list.' : '', said: log.map((x) => x.a).join('; ') }); }); }
    ui.steps(d.steps); next();
    return { hint() { ui.ringOn(row, d.hint); }, async play(right) { for (let i = 0; i < items.length; i++) { tap(right ? items[n].a : (items[n].a + 1) % d.into.length); await wait(ui, 30); ui.stage.closest('.tk').querySelector('.go').click(); await wait(ui, 30); } } };
  });
  P.fx = {
    /* a leak at a flange: the vapour rises or sinks as the real one does */
    leak(ui, box) {
      const s = svg('svg', { viewBox: '0 0 952 510', width: 952, height: 510 }, box); svg('rect', { x: 0, y: 462, width: 952, height: 48, fill: '#E7EBF0' }, s); svg('path', { d: 'M0 330H440M512 330H952', stroke: '#415C8F', 'stroke-width': 46 }, s); [440, 480].forEach((x) => svg('rect', { x, y: 288, width: 32, height: 84, fill: NAVY }, s)); svg('path', { d: 'M120 354V462M820 354V462', stroke: '#A2B7CF', 'stroke-width': 16 }, s);
      const cv = el('canvas', 'fx', box); cv.width = 952; cv.height = 510; const c = cv.getContext('2d'); let ps = [], dir = 0, col = '';
      ui.frame((dt) => { c.clearRect(0, 0, 952, 510); if (dir && ps.length < 170) { for (let i = 0; i < 3; i++) { ps.push({ x: 476, y: 330 + dir * -38, vx: (Math.random() - .5) * 90, vy: -dir * (40 + Math.random() * 60), a: 0, r: 8 + Math.random() * 16 }); } } ps.forEach((p) => { p.a += dt * .4; p.vy += -dir * 60 * dt; p.x += p.vx * dt; p.y += p.vy * dt; if (p.y > 448) { p.y = 448; p.vy = 0; p.vx *= 1.035; } if (p.y < 130) { p.y = 130; p.vy = 0; p.vx *= 1.02; } c.globalAlpha = Math.max(0, .5 * (1 - p.a)); c.fillStyle = col; c.beginPath(); c.arc(p.x, p.y, p.r * (1 + p.a * 1.6), 0, 7); c.fill(); }); ps = ps.filter((p) => p.a < 1); c.globalAlpha = 1; });
      return { reset() { dir = 0; ps = []; }, run(q) { dir = q.a === 0 ? 1 : -1; col = q.col || BLUE; } };
    }
  };

  /* ================================================================ 11 showme: tap the real thing (instead of dragging labels) */
  P.engine('showme', { name: 'Show me', varies: true }, (ui, d) => {
    ui.stage.style.background = d.ground || '#fff'; const ph = ui.photo(d.photo, [0, 76, 952, 632]), call = el('div', 'call', ui.stage), q = P.shuffle(d.parts.filter((x) => !x.decoy)), log = []; let n = 0, slip = false;
    const rect = (a) => { const p = ph.at(a.at[0], a.at[1]); return [p[0], p[1], a.at[2] * ph.sx, a.at[3] * ph.sy]; };
    function ask() { slip = false; call.textContent = d.one ? 'Tap it on the picture' : d.any ? 'Tap place ' + (n + 1) + ' of ' + q.length : 'Show me: ' + q[n].ask; ui.count((n + 1) + ' of ' + q.length); }
    /* any: which places are right is the question itself - they are never named, and taken in any order */
    const within = (b, x, y) => { const k = rect(b); return x > k[0] && x < k[0] + k[2] && y > k[1] && y < k[1] + k[3]; };
    function finish() { call.textContent = log.every((z) => z.ok) ? 'Everything is found' : d.one ? 'You tapped here' : 'Your wrong taps are marked with ✗'; const bad = log.filter((z) => !z.ok); ui.done(!bad.length, { head: bad.length ? d.one ? 'That was not it' : 'Look at these again' : 'You know where it is', what: bad.length && ui.open() ? 'Found on a second try:' : '', list: bad, said: log.map((x) => x.own || x.w.replace(/<[^>]+>/g, '').split(':')[0] + (x.ok ? '' : x.s ? ' (not found)' : ' (first tap wrong, then found)')).join('; ') }); }
    function tap(x, y) {
      if (n >= q.length || ui.ended()) { return; }
      if (d.any) { if (q.some((b) => b.got && within(b, x, y))) { return; } const i = q.findIndex((b) => within(b, x, y)); if (i >= 0) { const b = q[i]; q[i] = q[n]; q[n] = b; b.got = true; } }
      const a = q[n], r = rect(a);
      if (x > r[0] && x < r[0] + r[2] && y > r[1] && y < r[1] + r[3]) { const m = el('div', 'spot', ui.stage, '<span>' + a.name + '</span>'); m.style.cssText = 'left:' + r[0] + 'px;top:' + r[1] + 'px;width:' + r[2] + 'px;height:' + r[3] + 'px'; ui.keep(m.firstChild); ui.msg(a.name + (a.why ? ': ' + a.why : ''), 'good'); if (!slip) { ui.pick(a.k); } log.push({ ok: !slip, w: '<b>' + a.name + '</b>' + (a.why ? ': ' + a.why : '') }); n++; if (n < q.length) { ask(); } else { call.textContent = 'That is all of it.'; ui.go('See the result', finish); } } else { const near = d.parts.find((b) => { const k = rect(b); return x > k[0] && x < k[0] + k[2] && y > k[1] && y < k[1] + k[3]; }); if (near && near.decoy) { ui.pick(near.k); } if (!ui.open()) { const m = el('div', 'miss', ui.stage, '✗'); m.style.left = x + 'px'; m.style.top = y + 'px'; const mine = 'you tapped ' + (near ? near.name.charAt(0).toLowerCase() + near.name.slice(1) : 'another place');      /* where the place is the question, its name waits for the debrief */
        log.push(d.one || d.any ? { ok: false, w: a.name, s: 'Y' + mine.slice(1) + '.', own: mine } : { ok: false, w: a.name, s: a.name + ': ' + mine + '.' }); if (++n < q.length) { ui.msg('Not that one. On to the next.', 'bad'); ask(); } else { finish(); } return; } slip = true; const m = el('div', 'miss', ui.stage, '✗'); m.style.left = x + 'px'; m.style.top = y + 'px'; ui.after(900, () => m.remove()); const hit = near; ui.msg(hit ? 'That is: ' + hit.name + '.' + (hit.why ? ' ' + hit.why : '') : 'Not there. Look again.', 'bad'); }
    }
    ph.wrap.classList.add('hit'); ph.wrap.addEventListener('click', (e) => { const k = ui.stage.getBoundingClientRect(), z = k.width / 952; tap((e.clientX - k.left) / z, (e.clientY - k.top) / z); });
    ui.steps(['Read what is asked for', 'Tap it on the picture', 'Learn what it is for']); ui.step(1); ui.go('Tap the part on the picture'); ui.msg('Tap the picture.'); ask();
    return { hint() { ui.ringOn(call, 'Find this on the picture below'); }, async play(right) { if (!right) { tap(8, 84); } while (n < q.length) { const r = rect(q[n]); tap(r[0] + r[2] / 2, r[1] + r[3] / 2); await wait(ui, 20); } ui.stage.closest('.tk').querySelector('.go').click(); } };
  });

  /* ================================================================ 12 tape: stop the replay at the right moment (instead of a drag timeline) */
  P.engine('tape', { name: 'Stop the tape', varies: false }, (ui, d) => {
    ui.stage.classList.add('dark'); ui.photo(d.photo); el('div', 'scrim', ui.stage).style.background = 'rgba(1,17,17,.7)';
    const tell = el('div', 'tell', ui.stage), feed = el('ol', 'feed', tell), b = el('button', 'tap stopb', tell, 'STOP'); b.disabled = true; let n = -1, on = false, off = null; const S = d.events.findIndex((e) => e.stop);
    function tick() { n++; if (n >= d.events.length) { end(-1); return; } const e = d.events[n]; el('li', '', feed, '<time>' + e.t + '</time>' + e.w); }
    function start() { on = true; b.disabled = false; ui.step(1); ui.go('Tap STOP when you would step in'); ui.msg('The replay is running.'); tick(); off = ui.every(d.pace || 3400, () => { if (!ui.ended() && on) { tick(); } }); }
    b.onclick = () => { if (on) { end(n); } };
    function end(k) {
      on = false; if (off) { off(); } const ok = k === S || k === S + 1 && d.grace, e = d.events[Math.max(0, k)];
      const p = el('div', 'path', ui.stage, '<h3>What happened' + (ui.open() || k === S ? ', and where it should have stopped' : ', and where you stopped it') + '</h3><table>' + d.events.map((x, i) => '<tr><td style="width:84px">' + x.t + '</td><td style="width:auto" class="' + (ui.open() || k === S ? i === S ? 'y' : i > S ? 'n' : '' : '') + '">' + x.w + (i === S && (ui.open() || k === S) ? '<br>Stop here' + (x.stop === true ? '' : ': ' + x.stop) : '') + '</td><td style="width:120px;font-weight:800">' + (i === k ? 'You' : '') + '</td></tr>').join('') + '</table>'); p.scrollTop = 0;
      ui.done(ok, { head: ok ? 'You stopped it in time' : k < 0 ? 'Nobody stopped it' : k < S ? 'Too early' : 'Too late', what: ok ? '' : k < 0 || k > S ? 'It had already gone wrong before you stepped in.' : 'Nothing was wrong yet at that moment.', said: k < 0 ? 'not stopped' : 'stopped at: ' + e.w });
    }
    ui.steps(['Start the replay', 'Stop it the moment it goes wrong', 'Compare with what happened']); ui.msg(d.start); ui.go('Start the replay', start);
    return { hint() { ui.ringOn(on ? b : ui.stage.closest('.tk').querySelector('.go'), on ? 'Tap this at the right moment' : 'Start here'); }, async play(right) { start(); if (right) { while (n < S) { tick(); } b.click(); } else { end(S > 0 ? 0 : -1); } await wait(ui, 20); } };
  });

  /* ================================================================ the plain ways, in the same frame */

  /* ask: one or more steps of a question, one answer or several, a picture or a table above them */
  P.engine('ask', { name: 'Choose', varies: false }, (ui, d) => {
    ui.stage.style.background = '#fff'; let n = -1, s, on; const log = [], fig = d.fig ? ui.photo(d.fig, [0, 0, d.wide ? 952 : 440, d.wide ? 400 : 708], 'contain') : null;
    const box = el('div', 'askb', ui.stage); box.style.cssText = fig ? (d.wide ? 'left:0;top:400px;width:952px;height:308px' : 'left:440px;top:0;width:512px;height:708px') : 'left:0;top:0;width:952px;height:708px';
    function next() {
      n++; s = d.steps[n]; on = []; box.innerHTML = ''; box.className = 'askb' + (d.wide && fig ? ' under' : '') + (s.opts.length > 4 || (d.wide && fig && s.opts.length > 2) || (s.table && s.opts.length > 2) ? ' many' : '') + (s.opts.some((o) => o.img) ? ' pics' : '');
      if (s.said) { el('p', 'said', box, s.said); }
      if (s.table && s.opts.length < 4 && s.opts.every((o, i) => o.w === s.table[0][i + 1])) {       /* what is compared is what is tapped: a column each */
        const g = el('div', 'cols', box); g.style.gridTemplateColumns = '190px repeat(' + s.opts.length + ',1fr)';
        const col = (tag, k, cls) => el(tag, cls, g, s.table.map((r) => '<span>' + r[k] + '</span>').join(''));
        col('div', 0, 'col'); s.opts.forEach((o, i) => { const b = col('button', i + 1, 'col tap'); b.onclick = () => tap(o, b); o.b = b; });
        const long = Math.max(...s.table.slice(1).map((r) => Math.max(...r.map((x) => x.length)))), head = Math.max(...s.table[0].map((x) => x.length));
        if (long > 34 || head > 24) { g.classList.add('long'); }
        ui.msg(''); ui.step(0); ui.go('Tap your answer'); return;
      }
      if (s.table) { el('table', 'cmp', box, s.table.map((r, i) => '<tr>' + r.map((c) => (i ? '<td>' : '<th>') + c + (i ? '</td>' : '</th>')).join('') + '</tr>').join('')); } if (s.q) { el('h3', '', box, s.q); }
      const g = el('div', 'opts2', box); (s.keep ? s.opts : P.shuffle(s.opts)).forEach((o) => { const b = el('button', 'tap', g, (o.img ? '<img src="' + o.img + '" alt="">' : '') + '<span>' + o.w + '</span>'); b.onclick = () => tap(o, b); o.b = b; });
      if (d.steps.length > 1) { ui.count((n + 1) + ' of ' + d.steps.length); } ui.msg(s.multi ? 'Tap ' + s.multi + ' answers.' : ''); ui.step(0); ui.go(s.multi ? 'Tap ' + s.multi + ' answers' : 'Tap your answer');
    }
    function tap(o, b) { if (s.done) { return; } const i = on.indexOf(o); if (i >= 0) { on.splice(i, 1); b.classList.remove('on'); } else { if (!s.multi) { on.forEach((x) => x.b.classList.remove('on')); on = []; } else if (on.length >= s.multi) { ui.msg('You already have ' + s.multi + '. Tap one again to take it back.'); return; } on.push(o); b.classList.add('on'); } const left = (s.multi || 1) - on.length; ui.step(left ? 0 : 1); if (left) { ui.go(left + ' more'); } else { ui.go('Check', check); } }
    function check() {
      s.done = true; on.forEach((o) => ui.pick(o.k)); const ok = on.every((o) => o.ok) && s.opts.filter((o) => o.ok).length === on.length, bad = on.find((o) => !o.ok);
      s.opts.forEach((o) => { o.b.disabled = true; o.b.classList.remove('on'); o.b.classList.add(on.includes(o) ? (o.ok ? 'y' : 'n') : o.ok && (ok || ui.open()) ? 'should' : 'off'); });
      log.push({ ok, w: (s.said ? '<b>' + s.said + '</b>: ' : '') + (ok ? on[0].w : on.map((o) => o.w).join('; ')) + (bad && bad.why ? '. ' + bad.why : ''), a: on.map((o) => o.w).join('; ') }); ui.step(2);
      if (n + 1 < d.steps.length) { ui.msg(ok ? 'Right.' : bad && bad.why || 'Not right.', ok ? 'good' : 'bad'); ui.go('Next', next); } else { end(); }
    }
    function end() { const all = log.every((x) => x.ok), bad = log.filter((x) => !x.ok); ui.done(all, { head: all ? 'Right' : d.steps.length > 1 ? log.length - bad.length + ' of ' + log.length + ' right' : 'Not right', what: d.steps.length === 1 && bad.length ? (s.opts.find((o) => on.includes(o) && !o.ok) || {}).why || '' : '', list: d.steps.length > 1 ? bad : [], said: log.map((x) => x.a).join('; ') }); }
    ui.steps(d.words || ['Read and look', 'Choose your answer', 'Check it']); next();
    return { hint() { ui.ringOn(box.querySelector('.opts2, .cols'), 'Choose here'); }, async play(right) { for (let i = 0; i < d.steps.length; i++) { const w = s.opts.filter((o) => o.ok === right).concat(s.opts.filter((o) => o.ok !== right)).slice(0, s.multi || 1); w.forEach((o) => o.b.click()); await wait(ui, 20); ui.stage.closest('.tk').querySelector('.go').click(); await wait(ui, 20); if (i + 1 < d.steps.length) { ui.stage.closest('.tk').querySelector('.go').click(); await wait(ui, 20); } } } };
  });

  /* gaps: a sentence with its missing words, one row of words for each gap */
  P.engine('gaps', { name: 'Complete the sentence', varies: false }, (ui, d) => {
    ui.stage.style.background = '#fff'; const box = el('div', 'askb gaps', ui.stage); box.style.cssText = 'left:0;top:0;width:952px;height:708px'; const p = el('p', 'sent', box), got = {}; let done = false;
    if (d.fig) { ui.photo(d.fig, [28, 24, 420, 660], 'contain'); box.style.left = '470px'; box.style.width = '482px'; }
    const say = () => { if (d.labels) { p.innerHTML = 'Set every control'; return; } p.innerHTML = d.text.map((t, i) => t + (i < d.gaps.length ? ' <b class="gap' + (done ? got[i].ok ? ' y' : ' n' : '') + '">' + (got[i] ? got[i].w : (i + 1)) + '</b> ' : '')).join(''); };
    d.gaps.forEach((g, i) => { const r = el('div', 'gr', box, '<b>' + (d.labels ? d.labels[i] : i + 1) + '</b>'), o = el('div', 'o', r); if (d.labels) { r.classList.add('ctl2'); } (d.labels ? g : P.shuffle(g)).forEach((w) => { const b = el('button', 'tap', o, w.w); b.dataset.ok = w.ok ? 1 : 0; b.onclick = () => { got[i] = w; [...o.children].forEach((x) => x.classList.toggle('on', x === b)); say(); const left = d.gaps.length - Object.keys(got).length; ui.go(left ? left + (d.labels ? ' to set' : (left > 1 ? ' gaps' : ' gap') + ' to fill') : 'Check', left ? null : check); }; }); });
    function check() { done = true; say(); box.querySelectorAll('.o').forEach((o, i) => [...o.children].forEach((x) => { x.disabled = true; if (x.classList.contains('on')) { x.classList.remove('on'); x.classList.add(got[i].ok ? 'y' : 'n'); } else if (ui.open() && x.dataset.ok === '1') { x.classList.add('should'); } else { x.classList.add('off'); } })); const bad = d.gaps.filter((g, i) => !got[i].ok); ui.done(!bad.length, { what: bad.length ? d.gaps.length - bad.length + ' of ' + d.gaps.length + ' right.' : '', said: Object.keys(got).map((i) => got[i].w).join('; ') }); }
    ui.steps(d.words || ['Read the whole sentence', 'Tap a word for each gap', 'Check it']); say(); ui.go(d.gaps.length + (d.labels ? ' controls to set' : ' gaps to fill')); (d.start || []).forEach((w, i) => { if (w) { const b = [...box.querySelectorAll('.o')[i].children].find((x) => x.textContent.toLowerCase() === w.toLowerCase()); if (b) { b.click(); } } });
    return { hint() { ui.ringOn(box.querySelector('.gr'), d.labels ? 'Set this one' : 'Choose the word for gap 1'); }, async play(right) { box.querySelectorAll('.o').forEach((o) => [...o.children].find((b) => b.dataset.ok === (right ? '1' : '0')).click()); await wait(ui, 20); ui.stage.closest('.tk').querySelector('.go').click(); } };
  });

  /* mapspot: tap where a part sits on a map drawn by n2d.js, then see it */
  P.engine('mapspot', { name: 'Show me', varies: false }, (ui, d) => {
    ui.stage.style.background = '#fff'; const h = el('div', 'mp-stage', ui.stage); h.style.cssText = 'position:absolute;left:0;top:0;width:952px;height:708px'; h.setAttribute('data-n2d', d.n2d); let got = 0;
    const fig = (step) => { const f = h.__n2; if (f && f.spec) { f.spec.steps = [step]; f.relayout(); } };
    const pick = (k) => { if (got || !d.names[k - 1]) { return; } got = k; const ok = k === d.right; fig(ok ? { mark: k } : ui.open() ? { miss: k, mark: d.right } : { miss: k }); ui.done(ok, { head: ok ? 'That is it' : 'That is something else', what: ok ? '' : 'You tapped: ' + d.names[k - 1] + '.', said: d.names[k - 1] }); };
    h.addEventListener('n2d-pick', (e) => pick(+(e.detail || {}).spot || 0)); setTimeout(() => P.drawN2d(h), 0);
    ui.steps(['Look over the whole drawing', 'Tap where it is']); ui.step(1); ui.msg('Your first tap is your answer.'); ui.go('Tap the drawing');
    return { hint() { ui.ring(40, 60, 872, 560, 'It is somewhere in this drawing'); }, async play(right) { await wait(ui, 200); pick(right ? d.right : d.right === 1 ? 2 : 1); } };
  });

  /* paper: a filled-in document with wrong lines in it */
  P.engine('paper', { name: 'Check the document', varies: false }, (ui, d) => {
    ui.stage.style.background = '#D9DFE7'; const p = el('div', 'paper sheet', ui.stage, '<h3>' + d.title + '</h3><p>' + d.ref + '</p>'); p.style.cssText = 'left:86px;top:24px;width:780px;max-height:660px'; const on = new Set();
    const ls = d.lines.map((l, i) => { const b = el('button', 'ln', p, '<span>' + l.w + '</span><em></em>'); b.onclick = () => { if (ui.ended()) { return; } if (on.has(i)) { on.delete(i); } else { on.add(i); } b.classList.toggle('on', on.has(i)); ui.count(on.size + (on.size === 1 ? ' line' : ' lines') + ' marked'); ui.step(on.size ? 1 : 0); ui.go(on.size ? 'Hand it back' : 'Mark what is wrong', on.size ? check : null); }; return b; });
    function check() { let ok = true; d.lines.forEach((l, i) => { const m = on.has(i), good = m === !!l.bad; if (!good) { ok = false; } ls[i].disabled = true; if (m || (l.bad && ui.open())) { ls[i].classList.add(good ? 'y' : 'n'); ls[i].querySelector('em').textContent = m ? (l.bad ? l.why : 'This line is right.') : 'Missed. ' + l.why; } }); ui.done(ok, { head: ok ? 'Nothing gets past you' : 'It would have gone out like this', what: ok ? '' : [d.lines.filter((l, i) => l.bad && !on.has(i)).length, d.lines.filter((l, i) => !l.bad && on.has(i)).length].map((k, i) => k ? k + (i ? ' right' : ' wrong') + (k > 1 ? ' lines' : ' line') + (i ? ' marked as wrong.' : ' not marked.') : '').filter(Boolean).join(' '), said: [...on].map((i) => d.lines[i].w).join('; ') }); }
    ui.steps(['Read the document line by line', 'Mark every line that is wrong', 'Hand it back']); ui.msg('Tap a line to mark it. Tap it again to take the mark away.'); ui.go('Mark what is wrong');
    return { hint() { ui.ringOn(ls[0], 'Tap a line if it is wrong'); }, async play(right) { d.lines.forEach((l, i) => { if (!!l.bad === right) { ls[i].click(); } }); await wait(ui, 20); ui.stage.closest('.tk').querySelector('.go').click(); } };
  });

  /* parts: symptoms, parts to check one by one, then a name for the fault */
  P.engine('parts', { name: 'Find the fault', varies: false }, (ui, d) => {
    ui.stage.classList.add('dark'); const top = el('div', 'symp', ui.stage, '<b>What you notice</b>' + d.signs.map((s) => '<p>' + s + '</p>').join('')), g = el('div', 'pgrid', ui.stage), seen = new Set(); let pick = null;
    if (d.fig) { ui.photo(d.fig, [612, 0, 340, 210]); top.style.right = '360px'; } if (d.parts.length < 4) { g.style.gridTemplateColumns = '1fr'; }
    const bs = P.shuffle(d.parts).map((q) => { const b = el('button', 'tap', g, '<span>' + q.w + '</span><em>Tap to check</em>'); b.onclick = () => { if (ui.ended()) { return; } if (!seen.has(q)) { seen.add(q); b.classList.add('looked'); b.querySelector('em').textContent = q.see; ui.count(seen.size + ' of ' + d.parts.length + ' checked'); ui.step(1); ui.msg(q.w + ': ' + q.see); if (seen.size > 1) { ui.msg(q.w + ': ' + q.see + ' Tap a checked part again to name it as the fault.'); } if (!pick) { ui.go(seen.size > 1 ? 'Name the faulty part' : 'Check the parts'); } return; } pick = q; [...g.children].forEach((x) => x.classList.toggle('on', x === b)); ui.step(2); ui.msg('You name: ' + q.w + '.'); ui.go('This is the fault', () => { b.classList.remove('on'); b.classList.add(q.ok ? 'y' : 'n'); const r = d.parts.find((x) => x.ok); if (!q.ok && ui.open()) { bs.find((x) => x.q === r).b.classList.add('should'); } ui.done(q.ok, { head: q.ok ? 'Found after ' + seen.size + ' checks' : 'That part is sound', what: q.ok ? q.why || q.see : ui.open() ? 'It was: ' + r.w + '. ' + (r.why || r.see) : '', said: q.w }); }); }; return { q, b }; });
    ui.steps(['Read what you notice', 'Tap parts to check them', 'Tap the faulty one again to name it']); ui.count('0 of ' + d.parts.length + ' checked'); ui.msg('Check first what the signs point to.'); ui.go('Check the parts');
    return { hint() { ui.ringOn(bs[0].b, 'Tap a part to see what you find there'); }, async play(right) { bs.forEach((x) => x.b.click()); bs.find((x) => !!x.q.ok === right).b.click(); await wait(ui, 20); ui.stage.closest('.tk').querySelector('.go').click(); } };
  });

  /* table: tap a cell, then its value */
  P.engine('table', { name: 'Fill the table', varies: false }, (ui, d) => {
    ui.stage.style.background = '#fff'; const box = el('div', 'askb', ui.stage), got = {}; box.style.cssText = 'left:0;top:0;width:952px;height:708px;justify-content:flex-start'; let at = null, done = false; const cells = [];
    const t = el('table', 'grid', box, '<tr>' + d.head.map((h) => '<th>' + h + '</th>').join('') + '</tr>'); d.rows.forEach((r) => { const tr = el('tr', '', t, '<th>' + r[0] + '</th>'); r.slice(1).forEach((v, c) => { const b = el('button', 'cell', el('td', '', tr)); const o = { b, v, name: r[0] + ', ' + d.head[c + 1] }; b.onclick = () => sel(o); cells.push(o); }); });
    t.style.setProperty('--cell', Math.max(72, Math.min(116, Math.floor(420 / d.rows.length))) + 'px');      /* a short table uses the room there is */
    const pal = el('div', 'pal', box); d.values.forEach((v) => { const b = el('button', 'tap', pal, '<b>' + v + '</b>' + (d.legend && d.legend[v] ? '<small>' + d.legend[v] + '</small>' : '')); b.onclick = () => put(v); });
    if (d.values.length > 6 || d.values.length > 4 && d.values.some((v) => String(v).length > 12)) { pal.classList.add('two'); pal.style.gridTemplateColumns = 'repeat(' + Math.ceil(d.values.length / 2) + ',1fr)'; }
    const fit = () => { for (let h = parseFloat(t.style.getPropertyValue('--cell')); h > 48 && box.scrollHeight > box.clientHeight + 1; h -= 6) { t.style.setProperty('--cell', h - 6 + 'px'); } };      /* the values never run under the Check bar, a cell filled with a long one included */
    fit();
    function sel(o) { if (done) { return; } at = o; cells.forEach((x) => x.b.classList.toggle('at', x === o)); ui.step(1); ui.msg('<b>' + o.name + '</b>: which value?'); }
    function put(v) { if (done || !at) { return; } at.got = v; at.b.textContent = v; fit(); const i = cells.indexOf(at), nx = cells.slice(i + 1).concat(cells).find((x) => !x.got), left = cells.filter((x) => !x.got).length; ui.count(cells.length - left + ' of ' + cells.length + ' cells'); if (nx) { sel(nx); ui.go(left + ' to fill'); } else { cells.forEach((x) => x.b.classList.remove('at')); ui.step(2); ui.msg('Every cell is filled. Tap one to change it.'); ui.go('Check', check); } }
    function check() { done = true; const bad = cells.filter((x) => x.got !== x.v); cells.forEach((x) => { x.b.classList.remove('at'); x.b.classList.add(x.got === x.v ? 'y' : 'n'); }); ui.done(!bad.length, { head: bad.length ? cells.length - bad.length + ' of ' + cells.length + ' right' : 'Every cell is right', list: !ui.open() ? [] : bad.map((x) => ({ ok: false, w: x.name + ': ' + x.v + ', not ' + x.got, s: x.name + ': not ' + x.got })), said: cells.map((x) => x.name + ' ' + x.got).join('; ') }); }
    ui.steps(['Tap a cell', 'Tap its value', 'Check the whole table']); ui.go(cells.length + ' to fill'); sel(cells[0]); ui.step(0);
    return { hint() { ui.ringOn(pal, 'Tap the value for the blue cell'); }, async play(right) { cells.forEach((o) => { sel(o); put(right ? o.v : d.values.find((v) => v !== o.v)); }); await wait(ui, 20); ui.stage.closest('.tk').querySelector('.go').click(); } };
  });

  /* panel: every control drawn as what it is, turned to its position by a tap */
  const kindOf = (w) => /open|clos|shut/i.test(w) ? 'valve' : /run|start|stop/i.test(w) ? 'motor' : /press|ready|push/i.test(w) ? 'button' : 'lever';
  P.control = function (g, kind, k) {                    /* k: 1 on, open, running, pressed; 0 the other end */
    g.innerHTML = ''; const on = k > .5, c = on ? '#4FD6A0' : DIM, o = { stroke: c, 'stroke-width': 7, fill: 'none', 'stroke-linecap': 'round' };
    if (kind === 'valve') { svg('path', { d: 'M-86 0H-44M44 0H86', stroke: c, 'stroke-width': 16 }, g); svg('path', { d: 'M-44 -30L44 30V-30L-44 30Z', fill: on ? '#1C6B4F' : '#0C1E3A', stroke: c, 'stroke-width': 6, 'stroke-linejoin': 'round' }, g); svg('path', { d: 'M0 0V-52', ...o }, g); svg('path', { d: on ? 'M-34 -52H34' : 'M0 -86V-52M-9 -86H9', ...o, 'stroke-width': 11 }, g); }
    else if (kind === 'motor') { svg('circle', { r: 46, ...o, fill: on ? '#1C6B4F' : '#0C1E3A' }, g); svg('path', { d: 'M-20 -24L30 0L-20 24Z', fill: on ? '#fff' : DIM, opacity: on ? 1 : .5 }, g); }
    else if (kind === 'button') { svg('circle', { r: 56, fill: '#E9A51E' }, g); svg('circle', { r: on ? 34 : 42, fill: on ? '#8E1B14' : '#D93A2E', stroke: '#6E120C', 'stroke-width': 5 }, g); }
    else { svg('circle', { r: 50, ...o, fill: '#0C1E3A' }, g); svg('path', { d: 'M0 14V-40', ...o, 'stroke-width': 16, transform: 'rotate(' + (-50 + 100 * k) + ')' }, g); }
  };
  P.engine('panel', { name: 'Set the panel', varies: false }, (ui, d) => {
    ui.stage.classList.add('dark'); const got = {}, N = d.labels.length, cols = N < 4 ? N : N === 4 ? 2 : 3; let top = 0, done = false;
    if (d.fig) { ui.photo(d.fig, [0, 0, 952, 250], d.fig.node ? 'contain' : 'cover'); top = 250; }
    const box = el('div', 'panel', ui.stage); box.style.cssText = 'top:' + top + 'px;grid-template-columns:repeat(' + cols + ',1fr)';
    const each = d.labels.map((w, i) => { const c = el('div', 'ctl', box), s = svg('svg', { viewBox: '-100 -96 200 160' }, c), g = svg('g', {}, s), kind = kindOf(d.gaps[i].map((x) => x.w).join(' ')); el('b', '', c, w); const o = el('div', 'seg', c), first = (x) => /open|run|start|press|push|\bon\b/i.test(x.w), one = { c, set(v) { got[i] = v; const k = d.gaps[i].indexOf(v); P.control(g, kind, d.gaps[i].length > 2 ? k / (d.gaps[i].length - 1) : first(v) ? 1 : 0); [...o.children].forEach((x, j) => x.classList.toggle('on', j === k)); } }; P.control(g, kind, 0); d.gaps[i].forEach((v) => { el('button', 'tap', o, v.w).onclick = () => { if (!done) { one.set(v); left(); } }; }); s.style.cursor = 'pointer'; s.addEventListener('click', () => { if (!done) { one.set(d.gaps[i][(d.gaps[i].indexOf(got[i]) + 1) % d.gaps[i].length]); left(); } }); return one; });
    function left() { const n = N - Object.keys(got).length; ui.count(N - n + ' of ' + N + ' set'); ui.go(n ? n + ' to set' : 'Hand it over', n ? null : check); if (!n) { ui.step(2); ui.msg('Look at the whole panel once more.'); } else { ui.step(1); } }
    function check() { done = true; const bad = []; each.forEach((x, i) => { const ok = got[i].ok; x.c.classList.add(ok ? 'y' : 'n'); if (!ok) { bad.push({ ok: false, w: d.labels[i] + ': ' + d.gaps[i].find((v) => v.ok).w + ', not ' + got[i].w, s: d.labels[i] + ': not ' + got[i].w }); } }); ui.done(!bad.length, { head: bad.length ? 'The panel is not ready' : 'The panel is ready', what: bad.length ? N - bad.length + ' of ' + N + ' controls are right.' : '', list: ui.open() ? bad : [], said: d.labels.map((w, i) => w + ' ' + got[i].w).join('; ') }); }
    (d.start || []).forEach((w, i) => { const v = w && d.gaps[i].find((x) => x.w.toLowerCase() === w.toLowerCase()); if (v) { each[i].set(v); } });
    ui.steps(['Look at every control', 'Tap each one into its position', 'Hand it over']); left(); ui.step(0); ui.msg('Tap a control, or the position under it.');
    return { hint() { ui.ringOn(each[0].c, 'Set this one first'); }, async play(right) { each.forEach((x, i) => x.set(d.gaps[i].find((v) => !!v.ok === right))); left(); await wait(ui, 20); ui.stage.closest('.tk').querySelector('.go').click(); } };
  });

  /* number: read, look up, work it out, type it */
  P.engine('number', { name: 'Work it out', varies: false }, (ui, d) => {
    ui.stage.style.background = '#fff'; const box = el('div', 'work', ui.stage); let buf = '';
    const dial = d.scale && !d.fig;                          /* a value to set: the needle follows what is typed */
    const hand = dial ? P.dial(svg('g', { transform: 'translate(308 354) scale(2.9)' }, svg('svg', { viewBox: '0 0 952 708' }, ui.stage)), 0, 0, 86, d.scale, null, d.unit) : () => {}, needle = (v) => hand(v, (buf || '0') + ' ' + d.unit);      /* the dial says the number as it was typed */
    if (dial) { ui.stage.style.background = '#DCE7F3'; needle(0); }
    if (d.fig) { ui.photo(d.fig, [28, 28, 560, d.reads.length || d.rows.length ? 300 : 652], 'contain'); box.style.top = '344px'; }
    d.reads.forEach((r) => el('p', 'dev', box, r)); if (d.rows.length) { el('table', 'cmp', box, d.rows.map((r, i) => '<tr>' + r.map((c) => (i ? '<td>' : '<th>') + c + (i ? '</td>' : '</th>')).join('') + '</tr>').join('')); }
    const out = el('div', 'numout', ui.stage, '<b></b><span>' + d.unit + '</span>'), keys = el('div', 'keys', ui.stage); const solo = !dial && !d.fig && !d.reads.length && !d.rows.length ? 296 : 0; keys.style.cssText = 'left:' + (628 - solo) + 'px;top:150px;width:296px'; out.style.left = 628 - solo + 'px'; ['7', '8', '9', '4', '5', '6', '1', '2', '3', d.neg ? '−' : '.', '0', '←'].concat(d.neg && d.dec ? ['.'] : []).forEach((k) => { el('button', '', keys, k).onclick = () => type(k); });
    const val = () => parseFloat(buf.replace('−', '-')); function type(k) { if (ui.ended()) { return; } buf = k === '←' ? buf.slice(0, -1) : (buf + k).slice(0, 8); out.querySelector('b').textContent = buf; needle(Math.max(0, Math.min(d.scale || 0, val() || 0))); ui.step(buf ? 1 : 0); ui.go(isNaN(val()) ? 'Type your answer' : 'Check', isNaN(val()) ? null : check); }
    function check() { const ok = Math.abs(val() - d.ans) <= d.tol + 1e-9; out.classList.add(ok ? 'y' : 'n'); ui.done(ok, { head: ok ? 'Right' : 'Not right', what: ok ? (Math.abs(val() - d.ans) > 1e-9 ? 'The value is ' + d.ans.toFixed(d.dec) + ' ' + d.unit + '. Anything from ' + +(d.ans - d.tol).toFixed(6) + ' to ' + +(d.ans + d.tol).toFixed(6) + ' ' + d.unit + ' counts as right.' : '') : 'You typed ' + buf + ' ' + d.unit + '.' + (ui.open() ? ' It is ' + d.ans.toFixed(d.dec) + ' ' + d.unit + '.' : ''), said: buf + ' ' + d.unit }); }
    ui.steps(d.reads.length || d.rows.length ? ['Find the figures you need', 'Work it out and type it', 'Check it'] : dial ? ['Decide the value', 'Type it and watch the needle', 'Check it'] : ['Decide the value', 'Type it', 'Check it']); ui.msg('Answer in ' + d.unit + ', ' + d.round + '.'); ui.go('Type your answer');
    return { hint() { ui.ringOn(d.reads.length || d.rows.length ? box : keys, d.reads.length || d.rows.length ? 'The figures you need are here' : 'Type your answer here'); }, async play(right) { String((right ? d.ans : d.ans + d.tol * 9 + 3).toFixed(d.dec)).replace('-', '−').split('').forEach(type); await wait(ui, 20); ui.stage.closest('.tk').querySelector('.go').click(); } };
  });
}());

(function () {
  'use strict';
  const P = window.GBPlay, el = P.el, svg = P.svg;
  const wait = (ui, t) => new Promise((r) => ui.after(t, r));
  const INK = '#F3F8FD', DIM = '#A2B7CF', NAVY = '#0A2463', BLUE = '#53A7DB', AMB = '#E9A51E';
  const label = (g, x, y, t, o) => svg('text', Object.assign({ x, y, 'text-anchor': 'middle', 'font-size': 18, 'font-weight': 700, fill: INK }, o || {}), g, t);
  const go = (ui) => ui.stage.closest('.tk').querySelector('.go');

  /* ======================================================= gas: test the tank at three levels */
  P.engine('tanktest', { name: 'Test the tank', varies: true, own: true }, (ui, d) => {
    ui.stage.classList.add('dark');
    const s = svg('svg', { viewBox: '0 0 952 708' }, ui.stage), c = P.pick(d.cases), ys = [230, 400, 570], names = ['Top', 'Middle', 'Bottom'];
    const val = names.map((_, i) => ({ o2: P.between(...c.o2[i], 1), lel: P.between(...c.lel[i], 0) }));
    svg('rect', { x: 50, y: 150, width: 520, height: 490, rx: 60, fill: '#0C1E3A', stroke: DIM, 'stroke-width': 7 }, s);
    svg('path', { d: 'M262 152V92H358V152', fill: '#0A182E', stroke: DIM, 'stroke-width': 7 }, s); svg('path', { d: 'M20 150H262M358 150H600', stroke: DIM, 'stroke-width': 7 }, s);
    label(s, 310, 50, 'Hatch: you stand here', { fill: DIM, 'font-size': 17 });
    const fog = svg('g', { opacity: 0 }, s); names.forEach((_, i) => { for (let k = 0; k < val[i].lel * 3; k++) { svg('circle', { cx: 84 + Math.random() * 452, cy: ys[i] - 70 + Math.random() * 130, r: 5 + Math.random() * 6, fill: AMB, opacity: .7 }, fog); } });
    const hose = svg('path', { fill: 'none', stroke: AMB, 'stroke-width': 6 }, s), tip = svg('g', {}, s); svg('rect', { x: -13, y: -6, width: 26, height: 54, rx: 8, fill: AMB }, tip);
    let at = -1, t = 0, py = 120, busy = true; const got = {}, tags = [];
    ys.forEach((y, i) => { const g = svg('g', { class: 'hit' }, s); svg('rect', { x: 60, y: y - 78, width: 500, height: 156, fill: 'transparent' }, g); svg('line', { x1: 78, x2: 542, y1: y, y2: y, stroke: '#35507F', 'stroke-width': 2, 'stroke-dasharray': '6 8' }, g); label(g, 90, y - 14, names[i], { 'text-anchor': 'start', stroke: '#0C1E3A', 'stroke-width': 9, 'paint-order': 'stroke' }); tags[i] = label(g, 536, y - 14, 'not tested', { 'text-anchor': 'end', fill: DIM, 'font-size': 18, stroke: '#0C1E3A', 'stroke-width': 9, 'paint-order': 'stroke' }); g.addEventListener('click', () => lower(i)); });
    const lcd = ui.device(d.photo, d.lcd, [622, 28, 306, 412], .64); lcd.style.flexDirection = 'column'; lcd.style.justifyContent = 'space-evenly'; lcd.style.fontSize = '42px';
    const card = el('div', '', ui.stage, '<b style="display:block;font-size:19px;margin-bottom:6px">' + d.rule.title + '</b>' + d.rule.lines.join('<br>')); card.style.cssText = 'position:absolute;left:622px;top:462px;width:306px;font-size:18px;line-height:1.55;color:' + INK;
    function lower(i) { if (ui.ended()) { return; } at = i; t = 0; ui.step(0); ui.msg('The hose is ' + ['short', 'longer', 'longest'][i] + ': the sample needs time to reach the meter.'); ui.go('Wait for a steady reading'); ui.wait(d.lag[i] * 1000); busy = true; }
    function record() { got[at] = 1; tags[at].textContent = val[at].o2.toFixed(1) + ' % O₂   ' + val[at].lel + ' % LEL'; tags[at].setAttribute('fill', INK); const n = Object.keys(got).length; ui.count(n + ' of 3 levels recorded'); if (n < 3) { ui.msg(names[at] + ' recorded. Take the next level.', 'good'); ui.go('Tap the next level'); at = -1; } else { ask(); } }
    function ask() { ui.step(2); ui.msg('Three levels recorded. May anybody go in?'); card.innerHTML = '<b style="display:block;font-size:21px;margin-bottom:10px">May anybody go in?</b>'; [['Yes, with the permit', true], ['No, ventilate and test again', false]].forEach((o) => { const b = el('button', 'tap', card, o[0]); b.style.marginBottom = '10px'; b.dataset.safe = o[1] ? 1 : 0; b.onclick = () => end(o[1]); }); ui.go('Decide'); }
    function end(yes) { fog.setAttribute('opacity', 1); const ok = yes === c.safe; card.querySelectorAll('.tap').forEach((b) => { b.disabled = true; b.classList.add((b.dataset.safe === '1') !== yes ? 'off' : ok ? 'y' : 'n'); }); ui.done(ok, { head: ok ? (c.safe ? 'Right: this tank passed' : 'Right: nobody goes in') : (yes ? 'Someone would have gone into gas' : 'This tank was fit to enter'), what: c.say, said: yes ? 'Yes, enter' : 'No, ventilate and test again' }); }
    ui.frame((dt) => { const y = at < 0 ? 120 : ys[at]; py += (y - py) * Math.min(1, dt * 3); t += dt; tip.setAttribute('transform', 'translate(310 ' + py + ')'); hose.setAttribute('d', 'M310 70V' + py); });
    ui.every(160, () => { if (ui.ended()) { return; } const lag = at < 0 ? 1 : d.lag[at], k = at < 0 ? 0 : t < lag * .4 ? 0 : 1 - Math.exp(-(t - lag * .4) / (lag * .14)), v = at < 0 ? { o2: 20.9, lel: 0 } : val[at], settled = at >= 0 && t > lag; const o = settled ? v.o2 : 20.9 + (v.o2 - 20.9) * k, l = settled ? v.lel : v.lel * k; lcd.innerHTML = '<div>' + o.toFixed(1) + '<small style="display:block;font-size:17px">% O₂</small></div><div>' + Math.round(l) + '<small style="display:block;font-size:17px">% LEL</small></div>'; if (settled && busy && !got[at]) { busy = false; ui.step(1); ui.msg('Steady.', 'good'); ui.wait(0); ui.go('Record ' + names[at].toLowerCase(), record); } });
    ui.steps(['Tap a level to lower the hose there', 'Wait until steady, then record it', 'After three levels, decide']); ui.count('0 of 3 levels recorded'); ui.msg('The meter reads the air on deck: 20.9 % oxygen, no gas.'); ui.go('Tap a level in the tank');
    return { hint() { ui.ring(60, 152, 500, 156, 'Tap here to lower the hose to the top level'); }, async play(right) { for (let i = 0; i < 3; i++) { lower(i); do { await wait(ui, 300); } while (go(ui).disabled); go(ui).click(); await wait(ui, 60); } [...card.querySelectorAll('.tap')].find((b) => (b.dataset.safe === '1') === (c.safe === right)).click(); } };
  });

  /* ======================================================= VTS: which two will meet */
  P.engine('radar', { name: 'Read the traffic', varies: true, own: true }, (ui, d) => {
    ui.stage.classList.add('dark'); const s = svg('svg', { viewBox: '0 0 952 708' }, ui.stage), C = [354, 354], K = 330 / 6;
    [1, 2, 3].forEach((r) => svg('circle', { cx: C[0], cy: C[1], r: r * 110, fill: 'none', stroke: '#1E4B46', 'stroke-width': 2 }, s)); svg('path', { d: 'M24 354H684M354 24V684', stroke: '#1E4B46', 'stroke-width': 2 }, s);
    svg('path', { d: d.land, fill: '#2B3B2C', stroke: '#5C7A55', 'stroke-width': 3 }, s); const sweep = svg('path', { d: 'M354 354L354 24', stroke: '#4FD6A0', 'stroke-width': 3, opacity: .5 }, s);
    const cpa = (a, b) => { const dx = b.x - a.x, dy = b.y - a.y, vx = b.vx - a.vx, vy = b.vy - a.vy, vv = vx * vx + vy * vy, t = Math.max(0, -(dx * vx + dy * vy) / (vv || 1)); return { t: t * 60, d: Math.hypot(dx + vx * t, dy + vy * t) }; };
    const mk = (x, y, c, k) => ({ x, y, c, k, vx: k * Math.sin(c * Math.PI / 180), vy: -k * Math.cos(c * Math.PI / 180) });
    const names = P.shuffle(d.names); let ships, pair;
    for (let tries = 0; tries < 6000; tries++) {
      const t = P.between(14, 20) / 60, m = [P.between(-1.6, 1.6, 1), P.between(-1.2, 1.6, 1)], c1 = P.between(0, 359), c2 = (c1 + P.between(60, 150)) % 360, k1 = P.between(9, 14), k2 = P.between(9, 14), a = mk(0, 0, c1, k1), b = mk(0, 0, c2, k2); a.x = m[0] - a.vx * t; a.y = m[1] - a.vy * t; b.x = m[0] - b.vx * t + .1; b.y = m[1] - b.vy * t;
      const o = [0, 1, 2].map(() => mk(P.between(-4.6, 4.6, 1), P.between(-4, 4.6, 1), P.between(0, 359), P.between(6, 14))), all = [a, b, ...o];
      if (all.some((p) => Math.hypot(p.x, p.y) > 5.3 || p.x < -3.4 && p.y < -1)) { continue; } let fine = true; for (let i = 0; i < 5 && fine; i++) { for (let j = i + 1; j < 5; j++) { if (Math.hypot(all[i].x - all[j].x, all[i].y - all[j].y) < 1.7) { fine = false; } if (i + j > 1 && cpa(all[i], all[j]).d < 1 && cpa(all[i], all[j]).t < 40) { fine = false; } } }
      if (fine) { pair = [a, b]; ships = P.shuffle(all); break; }
    }
    if (!ships) { pair = [mk(-3, 1, 90, 12), mk(0.1, 4, 0, 12)]; ships = pair.concat([mk(4, -3, 45, 8), mk(-1, -3.8, 60, 9), mk(4.2, 2.4, 100, 10)]); }
    const sel = []; let ahead = 0, T = 0;
    ships.forEach((p, i) => { p.name = names[i]; p.g = svg('g', { class: 'hit' }, s); p.vec = svg('line', { stroke: '#4FD6A0', 'stroke-width': 3, 'stroke-dasharray': '7 6' }, p.g); p.end = svg('circle', { r: 6, fill: '#4FD6A0' }, p.g); svg('circle', { r: 36, fill: 'transparent', class: 'h' }, p.g); p.sh = svg('path', { d: 'M0 -17L10 15L0 9L-10 15Z', fill: '#4FD6A0' }, p.g); p.tx = label(p.g, 0, 0, p.name, { 'font-size': 16, 'text-anchor': 'start' }); p.g.addEventListener('click', () => choose(p)); });
    const side = el('div', '', ui.stage); side.style.cssText = 'position:absolute;left:704px;top:24px;width:224px;color:' + INK + ';font-size:17px;line-height:1.4'; el('b', '', side, 'Show where they will be in'); const vb = [0, 6, 12, 18].map((m) => { const b = el('button', 'tap dk', side, m ? m + ' minutes' : 'Now'); b.style.cssText = 'position:static;margin-top:10px'; b.onclick = () => { ahead = m; vb.forEach((q) => q.classList.toggle('on', q === b)); ui.step(1); draw(); }; return b; }); vb[0].classList.add('on'); const info = el('p', '', side, ''); info.style.margin = '20px 0 0';
    function draw() { ships.forEach((p) => { const x = C[0] + (p.x + p.vx * T / 60) * K, y = C[1] + (p.y + p.vy * T / 60) * K, on = sel.includes(p); p.g.setAttribute('visibility', x < 24 || x > 684 || y < 24 || y > 690 ? 'hidden' : 'visible'); p.g.querySelector('.h').setAttribute('cx', x); p.g.querySelector('.h').setAttribute('cy', y); p.sh.setAttribute('transform', `translate(${x} ${y}) rotate(${p.c})`); p.sh.setAttribute('fill', on ? AMB : '#4FD6A0'); p.tx.setAttribute('text-anchor', x > 540 ? 'end' : 'start'); p.tx.setAttribute('x', x > 540 ? x - 18 : x + 18); p.tx.setAttribute('y', ships.some((q) => q !== p && ships.indexOf(q) < ships.indexOf(p) && Math.hypot(C[0] + (q.x + q.vx * T / 60) * K - x, C[1] + (q.y + q.vy * T / 60) * K - y) < 60) ? y + 32 : y - 14); const ex = x + p.vx * ahead / 60 * K, ey = y + p.vy * ahead / 60 * K; p.vec.setAttribute('x1', x); p.vec.setAttribute('y1', y); p.vec.setAttribute('x2', ex); p.vec.setAttribute('y2', ey); p.end.setAttribute('cx', ex); p.end.setAttribute('cy', ey); p.end.setAttribute('opacity', ahead ? 1 : 0); [p.vec, p.end].forEach((n) => n.setAttribute(n === p.vec ? 'stroke' : 'fill', on ? AMB : '#4FD6A0')); }); info.innerHTML = sel.map((p) => '<b>' + p.name + '</b><br>course ' + String(p.c).padStart(3, '0') + '°, ' + p.k + ' kn').join('<br><br>'); }
    function choose(p) { if (ui.ended() || T) { return; } const i = sel.indexOf(p); if (i >= 0) { sel.splice(i, 1); } else { if (sel.length === 2) { sel.shift(); } sel.push(p); } ui.step(2); draw(); if (sel.length === 2) { ui.go('These two will meet', run); } else { ui.go('Tap ' + (sel.length ? 'the other ship' : 'two ships')); } }
    function run() { ui.go('Watch'); ui.msg('Time runs: one second is one minute.'); ahead = 0; vb.forEach((q) => { q.classList.remove('on'); q.disabled = true; }); const c = cpa(...pair), end = Math.max(8, c.t); ui.frame((dt) => { T += dt * 5; if (T >= end) { T = end; draw(); const ok = pair.every((p) => sel.includes(p)), told = ok || ui.open(), mine = told ? null : cpa(...sel); if (told) { pair.forEach((p) => p.sh.setAttribute('fill', '#FF3B30')); const x = C[0] + (pair[0].x + pair[0].vx * T / 60) * K, y = C[1] + (pair[0].y + pair[0].vy * T / 60) * K; svg('circle', { cx: x, cy: y, r: 30, fill: 'none', stroke: '#FF3B30', 'stroke-width': 5 }, s); } ui.done(ok, { head: ok ? 'You saw it ' + Math.round(c.t) + ' minutes early' : told ? 'It was the other pair' : 'These two pass clear', what: !told ? sel[0].name + ' and ' + sel[1].name + ' are never closer than ' + mine.d.toFixed(1) + ' nautical miles.' : pair[0].name + ' and ' + pair[1].name + ' pass ' + c.d.toFixed(1) + ' nautical miles apart after ' + Math.round(c.t) + ' minutes.', said: sel.map((p) => p.name).join(' and ') }); return false; } draw(); return true; }); }
    ui.every(50, () => { const a = performance.now() / 700; sweep.setAttribute('d', `M354 354L${354 + 330 * Math.sin(a)} ${354 - 330 * Math.cos(a)}`); });
    ui.steps(['Look at the traffic', 'Look ahead with the vectors', 'Tap the two that will meet']); ui.msg('The range is 6 nautical miles, 2 for each ring.'); ui.go('Tap two ships'); draw();
    return { hint() { ui.ringOn(vb[2], 'See where every ship will be in 12 minutes'); }, async play(right) { (right ? pair : ships.filter((p) => !pair.includes(p)).slice(0, 2)).forEach(choose); go(ui).click(); await wait(ui, 5200); } };
  });

  /* ======================================================= IT: the inbox */
  P.engine('inbox', { name: 'Clear the inbox', varies: false, own: true }, (ui, d) => {
    ui.stage.style.background = '#fff'; const list = el('div', 'mails', ui.stage), view = el('div', 'mail', ui.stage), said = {}, saw = {}, M = d.mails; let at = 0;
    const bs = M.map((m, i) => { const b = el('button', '', list); b.onclick = () => open(i); return b; });
    function side() { bs.forEach((b, i) => { b.className = i === at ? 'on' : ''; b.innerHTML = '<b>' + M[i].from + '</b>' + M[i].subject + '<br><em>' + (said[i] == null ? '' : said[i] ? 'Reported' : 'Kept') + '</em>'; }); }
    function open(i) { at = i; side(); const m = M[i]; view.innerHTML = '<h3>' + m.subject + '</h3>'; const w = el('button', 'who', view, '<b>' + m.from + '</b><br><u>Show the sender\'s address</u>'); w.onclick = () => { (saw[i] = saw[i] || {}).a = 1; w.innerHTML = '<b>' + m.from + '</b>'; const p = el('div', 'peek', null, m.addr); w.after(p); w.onclick = null; ui.step(1); }; el('div', '', view, m.body); if (m.link) { const l = el('button', 'lnk', view, m.link); l.onclick = () => { (saw[i] = saw[i] || {}).l = 1; l.after(el('div', 'peek', null, 'Goes to: ' + m.url)); l.onclick = null; ui.step(1); ui.msg('You looked where the link goes without opening it.', 'good'); }; } const a = el('div', 'acts', view); [['Report it', true], ['It is real, keep it', false]].forEach((o) => { const b = el('button', 'tap', a, o[0]); b.dataset.r = o[1] ? 1 : 0; if (said[i] === o[1]) { b.classList.add('on'); } b.onclick = () => judge(o[1]); }); ui.step(0); }
    function judge(r) { said[at] = r; const n = Object.keys(said).length; ui.count(n + ' of ' + M.length + ' decided'); ui.step(2); if (n === M.length) { side(); open(at); ui.msg('Every message is decided. You can still change one.'); ui.go('Close the inbox', end); } else { const nx = M.findIndex((_, i) => said[i] == null); open(nx); ui.msg('Next message.'); } }
    function end() { bs.forEach((b, i) => { b.className = said[i] === M[i].bad ? 'y' : 'n'; }); const l = M.map((m, i) => ({ ok: said[i] === m.bad, s: '<b>' + m.from + '</b>: ' + (said[i] === m.bad ? 'right' : said[i] ? 'you reported it' : 'you kept it'), w: '<b>' + m.from + '</b>: ' + m.why + (said[i] === m.bad && !saw[i] ? ' You decided without looking at the address.' : '') })), ok = l.every((x) => x.ok), hit = M.some((m, i) => m.bad && !said[i]); view.querySelectorAll('.acts .tap').forEach((b) => { b.disabled = true; if (b.classList.contains('on')) { b.classList.remove('on'); b.classList.add(said[at] === M[at].bad ? 'y' : 'n'); } }); ui.done(ok, { head: ok ? 'A clean inbox' : hit ? 'One of them got in' : 'You reported a real message', what: ok ? '' : l.filter((x) => x.ok).length + ' of ' + M.length + ' messages right.', list: ui.open() ? l : [], said: M.map((m, i) => m.from + ': ' + (said[i] ? 'reported' : 'kept')).join('; ') }); }
    ui.steps(['Open a message', 'Check the address and the link', 'Report it or keep it']); ui.count('0 of ' + M.length + ' decided'); ui.msg('Tapping a link here only shows where it goes.'); ui.go('Decide every message'); open(0);
    return { hint() { ui.ringOn(view.querySelector('.who'), 'Start with who really sent it'); }, async play(right) { M.forEach((m, i) => { at = i; judge(right ? m.bad : !m.bad); }); await wait(ui, 20); go(ui).click(); } };
  });

  /* ======================================================= project: the dock schedule */
  P.engine('plan', { name: 'Rescue the schedule', varies: false, own: true }, (ui, d) => {
    ui.stage.style.background = '#fff'; const g = el('div', 'gan', ui.stage), N = d.days || 12, J = d.jobs.map((j) => Object.assign({}, j)); let sel = null;
    const day = el('div', 'day', g, '<span></span>'), dc = el('div', 'cells', day); g.style.setProperty('--n', N); for (let i = 1; i <= N; i++) { const x = el('span', '', dc, i); if (i > d.due) { x.style.color = '#B4453A'; } }
    J.forEach((j) => { const r = el('div', 'row', g, '<b>' + j.w + '<small>' + (j.after.length ? 'after ' + j.after.map((a) => d.jobs.find((q) => q.id === a).s).join(' and ') : 'starts the job') + (j.crane ? ', crane' : '') + '</small></b>'), c = el('div', 'cells', r); for (let i = 1; i <= N; i++) { const b = el('button', 'c', c); b.setAttribute('aria-label', j.w + ', day ' + i); b.style.background = i > d.due ? '#FBECEA' : ''; b.onclick = () => { sel = j; move(j, i); }; } j.el = el('button', 'bar1', c, j.len > 2 ? j.len + ' days' : j.len > 1 ? j.len + ' days' : '1'); j.el.onclick = () => { sel = sel === j ? null : j; draw(); ui.step(1); ui.msg(sel ? j.w + ' selected. Tap the day it should start.' : ''); }; });
    const cr = el('div', 'row crane', g, '<b>Crane<small>' + (d.crane || 'one job at a time') + '</small></b>'), cc = el('div', 'cells', cr), ci = Array.from({ length: N }, () => el('i', '', cc)); const line = el('p', '', g, ''); line.style.cssText = 'margin:18px 0 0;font-size:21px;font-weight:700;color:' + NAVY;
    const load = () => ci.map((_, i) => J.filter((j) => j.crane && i + 1 >= j.at && i + 1 < j.at + j.len).length), last = () => Math.max(...J.map((j) => j.at + j.len - 1));
    function move(j, i) { j.at = Math.max(1, Math.min(N - j.len + 1, i)); draw(); ui.step(1); ui.msg(j.w + ' now starts on day ' + j.at + '.'); ui.go('Send the plan to the yard', send); }
    function draw() { J.forEach((j) => { j.el.style.left = 'calc(' + (j.at - 1) / N * 100 + '% + 2px)'; j.el.style.width = 'calc(' + j.len / N * 100 + '% - 4px)'; j.el.className = 'bar1' + (sel === j ? ' sel' : '') + (j.bad ? ' bad' : ''); }); load().forEach((v, i) => { ci[i].style.height = v * 34 + 'px'; ci[i].className = v > 1 ? 'bad' : ''; }); const e = last(), over = e - d.due; line.innerHTML = 'Undocked on day ' + e + (over > 0 ? '. ' + over + (over > 1 ? ' days' : ' day') + ' late: ' + (over * d.cost).toLocaleString('en') + ' ' + d.money : ', in time') + (load().some((v) => v > 1) ? '. The crane is booked twice.' : ''); line.style.color = over > 0 || load().some((v) => v > 1) ? '#B4453A' : NAVY; }
    function send() { const out = []; J.forEach((j) => j.after.forEach((a) => { const p = J.find((q) => q.id === a); if (j.at < p.at + p.len) { j.bad = 1; out.push({ ok: false, w: j.w + ' starts on day ' + j.at + ', but ' + p.s.toLowerCase() + ' ends on day ' + (p.at + p.len - 1) }); } })); const c = load().findIndex((v) => v > 1); if (c >= 0) { out.push({ ok: false, w: 'Two jobs need the crane on day ' + (c + 1) }); } if (last() > d.due) { out.push({ ok: false, w: 'The ship leaves the dock on day ' + last() + ', the booking ends on day ' + d.due }); } sel = null; draw(); if (out.length) { line.textContent = ''; } ui.done(!out.length, { head: out.length ? 'The yard sends it back' : 'In time, and it can be done', list: out, said: J.map((j) => j.w + ' day ' + j.at).join('; ') }); }
    ui.steps(['Tap a job', 'Tap the day it should start', 'Send the plan when it fits']); ui.msg(d.start); ui.go('Move a job first'); draw();
    return { hint() { ui.ringOn(J[d.hint].el, 'Tap this job, then tap an earlier or later day'); }, async play(right) { if (right) { J.forEach((j) => move(j, d.best[j.id])); } else { move(J[0], 1); } await wait(ui, 20); go(ui).click(); } };
  });

  /* ======================================================= electro: two probes, one open part */
  P.engine('probes', { name: 'Find the open phase', varies: true, own: true }, (ui, d) => {
    ui.stage.classList.add('dark'); const s = svg('svg', { viewBox: '0 0 952 708' }, ui.stage), xs = [130, 290, 450], ys = [92, 244, 396, 548], rows = ['Supply', 'After the fuses', 'After the contactor', 'To the motor'], kinds = ['Fuse', 'Contact', 'Overload'], f = [Math.floor(Math.random() * 3), Math.floor(Math.random() * 3)];
    const nodes = [], parts = []; let probe = [null, null], turn = 0, pick = null, n = 0;
    xs.forEach((x, p) => { svg('path', { d: `M${x} 40V${640}`, stroke: '#35507F', 'stroke-width': 7 }, s); label(s, x, 30, 'L' + (p + 1)); });
    kinds.forEach((k, r) => xs.forEach((x, p) => { const y = (ys[r] + ys[r + 1]) / 2, g = svg('g', { class: 'hit' }, s); const box = svg('rect', { x: x - 34, y: y - 32, width: 68, height: 64, fill: '#0A182E', stroke: DIM, 'stroke-width': 3 }, g); if (r === 0) { svg('path', { d: `M${x} ${y - 32}V${y + 32}`, stroke: DIM, 'stroke-width': 4 }, g); } if (r === 1) { svg('path', { d: `M${x} ${y - 32}V${y - 14}M${x} ${y + 32}V${y + 14}L${x - 3} ${y - 14}`, stroke: DIM, 'stroke-width': 5, fill: 'none' }, g); } if (r === 2) { svg('path', { d: `M${x} ${y - 32}V${y - 14}H${x - 14}V${y + 14}H${x}V${y + 32}`, stroke: DIM, 'stroke-width': 4, fill: 'none' }, g); } const o = { r, p, box, name: k + ' ' + 'L' + (p + 1), g }; g.addEventListener('click', () => { if (ui.ended()) { return; } pick = o; parts.forEach((q) => q.box.setAttribute('stroke', q === o ? AMB : DIM)); parts.forEach((q) => q.box.setAttribute('stroke-width', q === o ? 7 : 3)); if (n < 2) { ui.msg('Measure first: a guess is not a diagnosis.', 'bad'); return; } ui.step(2); ui.msg(o.name + ' chosen.'); ui.go('This one is open', end); }); parts.push(o); }));
    ys.forEach((y, r) => { label(s, 500, y + 6, rows[r], { 'text-anchor': 'start', fill: DIM, 'font-size': 16 }); xs.forEach((x, p) => { const g = svg('g', { class: 'hit' }, s); svg('circle', { cx: x, cy: y, r: 33, fill: 'transparent' }, g); const o = { x, y, r, p, name: rows[r].toLowerCase() + ', L' + (p + 1), dot: svg('circle', { cx: x, cy: y, r: 15, fill: INK, stroke: '#0A182E', 'stroke-width': 4 }, g) }; g.addEventListener('click', () => put(o)); nodes.push(o); }); });
    const leads = svg('g', { fill: 'none', 'stroke-width': 6, 'pointer-events': 'none' }, s);
    const lcd = ui.device(d.photo, d.lcd, [672, 60, 256, 470], .56); lcd.style.fontSize = '44px'; lcd.textContent = '---'; const note = el('p', '', ui.stage, d.note); note.style.cssText = 'position:absolute;left:672px;top:546px;width:256px;margin:0;font-size:17px;line-height:1.4;color:' + INK;
    const alive = (o) => !(o.p === f[1] && o.r > f[0]);
    function put(o) { if (ui.ended()) { return; } probe[turn] = o; turn = 1 - turn; leads.innerHTML = ''; probe.forEach((q, i) => { if (q) { svg('path', { d: `M${q.x} ${q.y}C${q.x + 150} ${q.y + 40} ${600} ${560} ${800} ${520}`, stroke: i ? '#71879F' : '#FF3B30' }, leads); svg('circle', { cx: q.x, cy: q.y, r: 19, stroke: i ? DIM : '#FF3B30' }, leads); } }); if (!probe[0] || !probe[1]) { ui.msg('Now the other probe.'); ui.step(0); return; } const [a, b] = probe, v = a === b ? 0 : alive(a) && alive(b) ? (a.p === b.p ? 0 : P.between(d.volts - 2, d.volts + 3)) : P.between(1, 9); n++; lcd.textContent = v; ui.count(n + (n === 1 ? ' measurement' : ' measurements')); ui.step(1); ui.msg(a.name.charAt(0).toUpperCase() + a.name.slice(1) + ' to ' + b.name + ': ' + v + ' V.'); if (!pick) { ui.go('Tap the part that is open'); } }
    function end() { const o = parts.find((q) => q.r === f[0] && q.p === f[1]), ok = pick === o, told = ok || ui.open(), red = told ? o : pick; red.box.setAttribute('stroke', '#FF3B30'); red.box.setAttribute('stroke-width', 8); ui.done(ok, { head: ok ? 'Found in ' + n + ' measurements' : told ? 'It was the ' + o.name.charAt(0).toLowerCase() + o.name.slice(1) : 'That part is not open', what: !told ? 'You named: ' + pick.name + '. Compare the voltage just before a part and just after it.' : 'Before the ' + o.name.charAt(0).toLowerCase() + o.name.slice(1) + ' there is ' + d.volts + ' V to the other phases. After it there is none.', said: pick.name + ' after ' + n + ' measurements' }); }
    ui.steps(['Tap two test points: red, then black', 'Read the meter, and move on', 'Tap the part that is open']); ui.count('0 measurements'); ui.msg(d.start); ui.go('Tap a test point');
    return { hint() { ui.ring(xs[0] - 34, ys[0] - 34, 228, 68, 'Start at the supply: L1, then L2'); }, async play(right) { put(nodes[0]); put(nodes[1]); put(nodes[3]); put(nodes[4]); const o = parts.find((q) => (q.r === f[0] && q.p === f[1]) === right); o.g.dispatchEvent(new MouseEvent('click', { bubbles: true })); await wait(ui, 20); go(ui).click(); } };
  });
}());
