/* The things a figure is drawn from: each a flat pictogram in a 100 x 100 box, in its tone.
   A figure never draws a named rectangle: a spec names a thing ("is": "firewall") and gets its picture.
   A thing the library does not have is made here once, then every course can name it. */
(function () {
  /* brand tokens from the page, each with its own value for a picture shown alone; the rest (wood, a yellow tester, a
     screen's glow) is the colour of the real thing */
  var ROOT = window.getComputedStyle ? getComputedStyle(document.documentElement) : null;
  function tok(name, dflt) {
    var v = ROOT ? String(ROOT.getPropertyValue(name) || '').trim() : '';
    return /^#[0-9a-f]{6}$/i.test(v) ? v : dflt;
  }
  var N = tok('--navy', '#0A2463'), W = tok('--white', '#FFFFFF'), S = tok('--steel', '#415C8F'), G = tok('--line-l', '#D3DBE5'),
    A = tok('--amber', '#E9A51E'), GOOD = tok('--good', '#12805A'), LED = tok('--good-d', '#4FD6A0'), RED = tok('--fig-hazard', tok('--warn', '#B4453A'));

  function pale(hex, k) {
    k = k == null ? 0.82 : k;
    var n = parseInt(hex.slice(1), 16), r = n >> 16, g = (n >> 8) & 255, b = n & 255;
    r = Math.round(r + (255 - r) * k); g = Math.round(g + (255 - g) * k); b = Math.round(b + (255 - b) * k);
    return 'rgb(' + r + ',' + g + ',' + b + ')';
  }
  function rect(x, y, w, h, f, rx, extra) { return '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '"' + (rx ? ' rx="' + rx + '"' : '') + ' fill="' + f + '"' + (extra || '') + '/>'; }
  function circ(cx, cy, r, f, extra) { return '<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="' + f + '"' + (extra || '') + '/>'; }
  function path(d, f, extra) { return '<path d="' + d + '" fill="' + (f || 'none') + '"' + (extra || '') + '/>'; }
  function line(d, s, w, extra) { return '<path d="' + d + '" fill="none" stroke="' + s + '" stroke-width="' + w + '" stroke-linecap="round" stroke-linejoin="round"' + (extra || '') + '/>'; }
  function arcs(cx, cy, rs, from, to, s, w) {
    return rs.map(function (r) {
      var a1 = from * Math.PI / 180, a2 = to * Math.PI / 180;
      return line('M' + (cx + r * Math.cos(a1)).toFixed(1) + ' ' + (cy + r * Math.sin(a1)).toFixed(1) + ' A' + r + ' ' + r + ' 0 0 1 ' + (cx + r * Math.cos(a2)).toFixed(1) + ' ' + (cy + r * Math.sin(a2)).toFixed(1), s, w);
    }).join('');
  }
  function monitor(x, y, w, h, inner) {
    return rect(x, y, w, h, N, 6) + rect(x + 5, y + 5, w - 10, h - 10, inner, 3) +
      rect(x + w / 2 - 6, y + h, 12, 9, S) + rect(x + w / 2 - 20, y + h + 9, 40, 6, N, 3);
  }
  function person(t, head) {
    return path('M22 96 V76 a28 26 0 0 1 56 0 V96 Z', t) + circ(50, 30, 17, head || N) + path('M38 52 l12 14 l12 -14', 'none', ' stroke="' + W + '" stroke-width="3" opacity=".7"');
  }

  var T = {
    sensor: function (t, p) {
      return line('M50 12 C50 2 70 2 74 12 C78 22 90 20 92 12', N, 4) +
        rect(32, 12, 36, 22, t, 5) + rect(32, 12, 36, 7, N, 4, ' opacity=".22"') +
        path('M38 34 h24 l-3 10 h-18 z', N) +
        path('M43 44 h14 v38 q0 10 -7 14 q-7 -4 -7 -14 z', S) +
        line('M43 56h14 M43 64h14 M43 72h14', W, 2, ' opacity=".55"') +
        arcs(50, 86, [20, 30], 200, 340, t, 4);
    },
    controller: function (t, p) {
      var s = '';
      for (var i = 0; i < 7; i++) { s += rect(19 + i * 9.5, 12, 6, 9, S, 1) + rect(19 + i * 9.5, 79, 6, 9, S, 1); }
      return s + rect(14, 20, 72, 60, t, 7) + rect(14, 20, 72, 11, N, 6, ' opacity=".22"') +
        rect(22, 39, 34, 26, W, 3) + line('M27 58 l7 -8 l7 5 l9 -11', t, 3.5) +
        circ(68, 42, 4.5, LED) + circ(68, 54, 4.5, A) + circ(68, 66, 4.5, LED);
    },
    screen: function (t, p) {
      return monitor(8, 12, 84, 58, p) + line('M18 54 L30 46 L40 50 L52 34 L62 42 L74 30', t, 4.5) +
        path('M68 58 l9 -16 l9 16 z', A) + rect(76, 47, 2, 6, N) + rect(76, 55, 2, 2, N);
    },
    pc: function (t, p) {
      return monitor(4, 16, 66, 48, p) + line('M14 50 h30 M14 40 h40 M14 30 h22', t, 4) +
        rect(74, 20, 22, 66, t, 4) + rect(78, 28, 14, 4, W, 1, ' opacity=".8"') + circ(85, 74, 3.5, LED);
    },
    laptop: function (t, p) {
      return path('M22 18 h56 a5 5 0 0 1 5 5 v41 h-66 v-41 a5 5 0 0 1 5 -5 z', N) + rect(23, 23, 54, 37, p, 2) +
        line('M30 50 h26 M30 40 h36 M30 31 h18', t, 4) + path('M6 66 h88 l-8 12 h-72 z', S) + rect(42, 66, 16, 3, G, 1);
    },
    server: function (t, p) {
      var s = '';
      [12, 39, 66].forEach(function (y) {
        s += rect(18, y, 64, 23, t, 4) + rect(18, y, 64, 6, N, 3, ' opacity=".2"') +
          line('M26 ' + (y + 14) + ' h28', W, 3, ' opacity=".7"') + circ(68, y + 13, 3.5, LED) + circ(76, y + 13, 3.5, LED);
      });
      return s;
    },
    switch: function (t, p) {
      var s = rect(4, 30, 92, 40, t, 6) + rect(4, 30, 92, 8, N, 5, ' opacity=".2"');
      for (var i = 0; i < 8; i++) { s += rect(10 + i * 10.6, 48, 8, 11, W, 1.5) + circ(14 + i * 10.6, 42, 2.4, LED); }
      return s;
    },
    router: function (t, p) {
      return line('M30 52 L22 14 M70 52 L78 14', N, 5) + circ(22, 14, 4, N) + circ(78, 14, 4, N) +
        rect(12, 50, 76, 30, t, 7) + rect(12, 50, 76, 8, N, 6, ' opacity=".2"') +
        circ(26, 68, 3.5, LED) + circ(36, 68, 3.5, LED) + circ(46, 68, 3.5, A) + line('M60 68 h18', W, 3, ' opacity=".7"');
    },
    firewall: function (t, p) {
      var B = '#C2493A', s = path('M50 4 C62 16 66 24 60 34 C70 30 72 22 70 16 C80 26 80 40 70 46 H30 C20 40 22 26 32 18 C32 26 36 30 40 32 C34 20 40 12 50 4 Z', A) +
        path('M50 22 C56 30 58 36 54 42 H44 C40 36 44 28 50 22 Z', '#FFD34D');
      [[46, 0], [62, 1], [78, 0]].forEach(function (r) {
        for (var i = 0; i < 4; i++) { var x = 8 + i * 22 - (r[1] ? 11 : 0); var w = 20; if (x < 8) { w -= 8 - x; x = 8; } if (x + w > 92) w = 92 - x; s += rect(x, r[0], w, 14, B, 2); }
      });
      return s;
    },
    wifi: function (t, p) {
      return arcs(50, 58, [12, 24, 36], 220, 320, t, 7) + circ(50, 58, 6, t) + path('M18 76 h64 a8 8 0 0 1 0 14 h-64 a8 8 0 0 1 0 -14 z', N) + circ(50, 83, 3, LED);
    },
    vsat: function (t, p) {
      return arcs(66, 22, [10, 20], 260, 350, t, 5) + path('M24 62 a26 26 0 0 1 52 0 z', W, ' stroke="' + N + '" stroke-width="4"') +
        line('M36 46 q14 -10 28 0', G, 3) + rect(42, 62, 16, 22, S) + rect(28, 84, 44, 8, N, 3);
    },
    satellite: function (t, p) {
      var s = rect(4, 40, 30, 20, t, 2) + rect(66, 40, 30, 20, t, 2) + line('M14 40v20 M24 40v20 M76 40v20 M86 40v20', W, 2, ' opacity=".6"') +
        line('M34 50 h8 M58 50 h8', N, 4) + rect(40, 34, 20, 32, S, 4) + path('M42 72 q8 14 16 0 z', G, ' stroke="' + N + '" stroke-width="3"');
      return s;
    },
    constellation: function (t, p) {
      function sat(x, y, k) { return '<g transform="translate(' + x + ' ' + y + ') scale(' + k + ')">' + rect(-22, -6, 14, 12, t, 1) + rect(8, -6, 14, 12, t, 1) + rect(-7, -9, 14, 18, S, 3) + '</g>'; }
      return arcs(50, 160, [120], 235, 305, G, 3) + sat(22, 52, 0.9) + sat(52, 40, 0.9) + sat(82, 52, 0.9) + path('M0 96 Q50 74 100 96 Z', pale('#1F78C8', 0.6));
    },
    mast: function (t, p) {
      return line('M50 14 L34 94 M50 14 L66 94 M38 74 L62 74 M41 56 L59 56 M44 38 L56 38 M38 74 L59 56 M41 56 L56 38', N, 4) +
        rect(44, 18, 4, 16, t) + rect(52, 18, 4, 16, t) + arcs(50, 24, [14, 24], 200, 250, t, 5) + arcs(50, 24, [14, 24], 290, 340, t, 5);
    },
    office: function (t, p) {
      var s = rect(30, 14, 52, 80, t, 3) + rect(8, 46, 24, 48, S, 2);
      for (var r = 0; r < 5; r++) for (var c = 0; c < 3; c++) s += rect(37 + c * 15, 22 + r * 13, 9, 8, W, 1, ' opacity=".85"');
      return s + rect(12, 54, 6, 6, W, 1, ' opacity=".6"') + rect(22, 54, 6, 6, W, 1, ' opacity=".6"') + rect(50, 82, 12, 12, N, 1);
    },
    globe: function (t, p) {
      return circ(50, 50, 40, t) + '<ellipse cx="50" cy="50" rx="17" ry="40" fill="none" stroke="' + W + '" stroke-width="3" opacity=".8"/>' +
        line('M10 50 h80 M16 30 h68 M16 70 h68', W, 3, ' opacity=".8"');
    },
    malware: function (t, p) {
      return line('M30 44 L14 36 M30 58 L12 58 M32 72 L16 82 M70 44 L86 36 M70 58 L88 58 M68 72 L84 82 M42 22 L36 10 M58 22 L64 10', N, 4) +
        '<ellipse cx="50" cy="60" rx="22" ry="28" fill="' + RED + '"/>' + circ(50, 28, 13, N) + line('M50 36 V86', N, 3, ' opacity=".5"') + circ(44, 26, 3, W) + circ(56, 26, 3, W);
    },
    engine: function (t, p) {
      var s = '';
      for (var i = 0; i < 4; i++) s += rect(16 + i * 14, 20, 11, 16, S, 2);
      return s + rect(10, 34, 64, 44, t, 5) + rect(10, 34, 64, 8, N, 4, ' opacity=".2"') + line('M18 54 h48 M18 64 h48', W, 3, ' opacity=".5"') +
        circ(82, 60, 15, N) + circ(82, 60, 6, G) + rect(6, 78, 90, 8, N, 2);
    },
    gnss: function (t, p) {
      return line('M28 26 L46 52 M50 18 L50 50 M72 26 L54 52', t, 3, ' stroke-dasharray="4 5"') + circ(26, 22, 6, t) + circ(50, 14, 6, t) + circ(74, 22, 6, t) +
        path('M28 66 a22 14 0 0 1 44 0 z', W, ' stroke="' + N + '" stroke-width="4"') + rect(46, 66, 8, 22, S) + rect(36, 88, 28, 6, N, 3);
    },
    gyro: function (t, p) {
      var s = circ(50, 50, 42, N) + circ(50, 50, 36, W) + circ(50, 50, 26, p);
      for (var a = 0; a < 360; a += 30) { var r = a * Math.PI / 180; s += line('M' + (50 + 30 * Math.sin(r)).toFixed(1) + ' ' + (50 - 30 * Math.cos(r)).toFixed(1) + ' L' + (50 + 35 * Math.sin(r)).toFixed(1) + ' ' + (50 - 35 * Math.cos(r)).toFixed(1), N, 2.5); }
      return s + path('M50 16 L58 50 L50 46 L42 50 Z', t) + path('M50 84 L58 50 L50 54 L42 50 Z', S) + circ(50, 50, 4, N);
    },
    radar: function (t, p) {
      return circ(50, 50, 44, N) + circ(50, 50, 38, '#0E2A47') + '<circle cx="50" cy="50" r="25" fill="none" stroke="' + t + '" stroke-width="1.5" opacity=".6"/><circle cx="50" cy="50" r="12" fill="none" stroke="' + t + '" stroke-width="1.5" opacity=".6"/>' +
        path('M50 50 L50 12 A38 38 0 0 1 83 31 Z', t, ' opacity=".45"') + line('M50 50 L83 31', t, 2.5) + circ(64, 34, 4, A) + circ(30, 64, 3.5, A) + circ(70, 66, 3, A);
    },
    ais: function (t, p) {
      return arcs(50, 30, [12, 22], 220, 320, t, 4.5) + rect(16, 34, 68, 50, N, 6) + rect(22, 40, 56, 38, p, 3) +
        path('M50 46 L58 70 L50 64 L42 70 Z', t) + circ(34, 52, 3, S) + circ(68, 60, 3, S);
    },
    ecdis: function (t, p) {
      return monitor(6, 12, 88, 60, '#CFE8F7') + path('M11 17 h30 q6 12 -2 22 q-10 10 -4 24 h-24 z', '#EAD9A6') +
        line('M44 62 L58 44 L80 30', RED, 3.5, ' stroke-dasharray="6 5"') + circ(58, 44, 3.5, RED) + path('M44 56 l5 8 l-10 0 z', N);
    },
    conning: function (t, p) {
      return monitor(6, 12, 88, 60, p) + arcs(50, 60, [26], 200, 340, N, 3) + line('M50 60 L64 40', t, 5) + circ(50, 60, 4, N) +
        rect(36, 20, 28, 12, N, 3) + rect(40, 24, 5, 4, W) + rect(47.5, 24, 5, 4, W) + rect(55, 24, 5, 4, W);   /* a heading readout, no words: a picture's words under the reading floor */
    },
    socket: function (t, p) {
      return rect(20, 14, 60, 72, W, 9, ' stroke="' + N + '" stroke-width="4"') + path('M36 38 h28 v20 h-6 v6 h-16 v-6 h-6 z', N) + circ(50, 24, 2.5, S) + circ(50, 76, 2.5, S);
    },
    person: function (t) { return person(t); },
    manager: function (t) { return person(t) + rect(58, 62, 18, 24, W, 2, ' stroke="' + N + '" stroke-width="2.5"') + line('M62 70 h10 M62 76 h10', S, 2); },
    sponsor: function (t) { return person(t) + path('M50 56 l5 6 l-5 20 l-5 -20 z', A); },
    attendant: function (t) { return person(t) + rect(64, 58, 12, 22, N, 3) + line('M72 58 V42', N, 3) + circ(70, 66, 2.5, LED); },
    permit: function (t, p) {
      return rect(18, 12, 64, 82, '#9A6B3C', 7) + rect(24, 22, 52, 66, W, 2) + rect(38, 6, 24, 12, N, 4) +
        line('M32 34 h36 M32 44 h28 M32 54 h32', G, 4) + line('M44 70 l7 8 l16 -18', GOOD, 6);
    },
    padlock: function (t, p) {
      return line('M34 46 V32 a16 16 0 0 1 32 0 V46', N, 9) + rect(22, 44, 56, 44, t, 8) + circ(50, 62, 6, N) + rect(47, 64, 6, 12, N, 2) +
        line('M78 60 L88 74', S, 3) + rect(80, 72, 14, 20, RED, 2);
    },
    fan: function (t, p) {
      return circ(50, 50, 44, N) + circ(50, 50, 38, W) + '<g class="n2-spin">' +
        [0, 120, 240].map(function (a) { return '<path transform="rotate(' + a + ' 50 50)" d="M50 50 C44 34 46 18 56 14 C64 22 60 38 50 50 Z" fill="' + t + '"/>'; }).join('') + '</g>' + circ(50, 50, 7, N);
    },
    detector: function (t, p) {
      return rect(26, 8, 48, 86, '#F2B705', 12) + rect(32, 14, 36, 8, N, 3, ' opacity=".35"') + rect(32, 28, 36, 28, '#163A2A', 4) +
        rect(37, 35, 26, 5, LED, 1) + rect(37, 44, 16, 5, LED, 1) +
        circ(40, 70, 5, N) + circ(60, 70, 5, N) + rect(40, 82, 20, 5, N, 2, ' opacity=".4"');
    },
    manhole: function (t, p) {
      return '<ellipse cx="50" cy="56" rx="44" ry="22" fill="' + S + '"/><ellipse cx="50" cy="56" rx="34" ry="15" fill="' + N + '"/>' +
        line('M38 44 V96 M62 44 V96 M38 58 h24 M38 72 h24 M38 86 h24', A, 4) + '<ellipse cx="50" cy="56" rx="44" ry="22" fill="none" stroke="' + N + '" stroke-width="3"/>';
    },
    document: function (t, p) {
      return path('M22 8 h40 l18 18 v66 h-58 z', W, ' stroke="' + N + '" stroke-width="4" stroke-linejoin="round"') + path('M62 8 v18 h18', 'none', ' stroke="' + N + '" stroke-width="4"') +
        line('M32 40 h36 M32 52 h36 M32 64 h26 M32 76 h30', t, 4);
    },
    change: function (t, p) {
      return T.document(t, p) + path('M58 86 L86 44 L94 50 L66 92 L56 94 Z', A) + path('M86 44 L94 50', 'none', ' stroke="' + N + '" stroke-width="3"');
    },
    plan: function (t, p) {
      return rect(10, 14, 80, 72, W, 5, ' stroke="' + N + '" stroke-width="4"') + rect(18, 26, 30, 9, t, 2) + rect(36, 42, 34, 9, t, 2) + rect(54, 58, 28, 9, A, 2) + line('M18 76 h64', G, 3);
    },
    calendar: function (t, p) {
      var s = rect(10, 16, 80, 74, W, 6, ' stroke="' + N + '" stroke-width="4"') + rect(10, 16, 80, 18, t, 6) + rect(26, 8, 6, 16, N, 2) + rect(68, 8, 6, 16, N, 2);
      for (var r = 0; r < 3; r++) for (var c = 0; c < 4; c++) s += rect(18 + c * 17, 42 + r * 15, 12, 10, r === 1 && c === 2 ? A : G, 2);
      return s;
    },
    check: function () { return circ(50, 50, 42, GOOD) + line('M30 52 l13 14 l27 -30', W, 9); },
    tester: function (t, p) {
      var s = rect(14, 22, 72, 56, t, 8) + rect(22, 32, 56, 20, N, 3);
      for (var i = 0; i < 8; i++) s += circ(28 + i * 6.3, 42, 2.4, i === 5 ? RED : LED);
      for (i = 0; i < 8; i++) s += rect(26.8 + i * 6.3, 62, 2.4, 8, W, 1);   /* a tick under each port, no digits */
      return s + line('M14 50 H4 M86 50 H96', N, 5);
    },
    cable: function (t, p) {
      return line('M18 30 C40 0 60 100 82 70', t, 7) + rect(6, 20, 18, 16, W, 2, ' stroke="' + N + '" stroke-width="3"') + rect(76, 64, 18, 16, W, 2, ' stroke="' + N + '" stroke-width="3"');
    },
    pump: function (t, p) {
      return rect(56, 14, 16, 26, S, 2) + rect(52, 10, 24, 6, N, 2) + circ(48, 56, 34, t) + circ(48, 56, 20, W) +
        '<g class="n2-spin">' + [0, 60, 120, 180, 240, 300].map(function (a) { return '<path transform="rotate(' + a + ' 48 56)" d="M48 56 Q54 46 48 38" fill="none" stroke="' + N + '" stroke-width="4" stroke-linecap="round"/>'; }).join('') + '</g>' + circ(48, 56, 5, N);
    },
    valve: function (t, p) {
      return line('M50 46 V18', N, 5) + '<ellipse cx="50" cy="16" rx="24" ry="7" fill="none" stroke="' + RED + '" stroke-width="6"/>' +
        path('M10 34 L50 56 L10 78 Z', t) + path('M90 34 L50 56 L90 78 Z', t) + circ(50, 56, 7, N);
    },
    three_way: function (t, p) {
      return line('M50 46 V24', N, 5) + rect(38, 8, 24, 18, S, 5) + path('M8 34 L50 56 L8 78 Z', t) + path('M92 34 L50 56 L92 78 Z', t) +
        path('M30 96 L50 56 L70 96 Z', t) + circ(50, 56, 7, N);
    },
    cooler: function (t, p) {
      return rect(26, 6, 12, 18, S, 2) + rect(62, 76, 12, 18, S, 2) + rect(10, 20, 80, 60, t, 14) + rect(18, 30, 64, 40, W, 4) +
        line('M24 40 h52 M24 50 h52 M24 60 h52', N, 3, ' opacity=".55"') + rect(4, 28, 8, 44, N, 2) + rect(88, 28, 8, 44, N, 2);
    },
    tank: function (t, p) {
      return rect(20, 10, 60, 82, W, 6, ' stroke="' + N + '" stroke-width="4"') + rect(22, 46, 56, 44, t, 3) + line('M22 46 h56', N, 2, ' opacity=".4"');
    },
    /* a reciprocating cargo compressor on its skid: two finned cylinders standing on the crankcase, the motor beside it
       through a coupling, the suction header over the cylinder heads and the discharge line out to the right */
    compressor: function (t, p) {
      var s = rect(2, 84, 96, 10, N, 5) + rect(70, 46, 28, 38, S, 6) + rect(78, 38, 12, 8, N, 2);
      for (var i = 0; i < 4; i++) s += rect(75 + i * 6, 52, 2.5, 26, N, 1, ' opacity=".3"');
      s += rect(58, 68, 12, 7, N, 1) + rect(8, 58, 52, 26, t, 4) + rect(15, 68, 38, 10, p, 3) +
        rect(3, 68, 6, 8, S) + rect(1, 64, 3, 16, N, 1);
      [12, 28, 44].forEach(function (x) {
        s += rect(x, 28, 11, 31, t, 1) + rect(x - 1.5, 23, 14, 6, N, 2);
        [36, 42, 48].forEach(function (y) { s += rect(x, y, 11, 2.5, N, 1, ' opacity=".35"'); });
        s += line('M' + (x + 5.5) + ' 23 V15', S, 4);
      });
      return s + line('M17.5 15 H66', S, 4) + rect(64, 9, 4, 12, N, 1);
    },
    /* a marine loading arm: the riser on its base, the inboard arm up to the swivel, the outboard arm hanging down to the
       coupler on the ship's manifold flange, the counterweight behind the riser head */
    loading_arm: function (t, p) {
      var s = rect(4, 90, 34, 6, N, 2) + rect(14, 26, 10, 64, S, 2) + rect(11, 58, 16, 5, N, 2) +
        line('M17 26 L8 32', N, 6) + rect(0, 28, 13, 26, N, 3) +
        line('M17 26 L72 12', t, 10) + circ(17, 26, 8, N) + circ(17, 26, 3, W) + circ(72, 12, 7, N) +
        line('M72 12 L76 62', t, 9) + circ(76, 64, 5.5, N) + rect(72, 68, 8, 22, S) + rect(68, 67, 16, 6, N, 2);
      [70.5, 76, 81.5].forEach(function (x) { s += circ(x, 70, 1.2, W); });
      return s;
    },
    /* a pipe header on deck: a lagged run with bolted flanges, a branch up to a valve with its handwheel and a branch down */
    pipe: function (t, p) {
      var s = rect(2, 42, 96, 20, t, 3) + rect(30, 26, 10, 18, t) + rect(44, 60, 10, 20, t) + rect(80, 28, 10, 16, t);
      [[27, 22, 16], [41, 80, 16]].forEach(function (b) { s += rect(b[0], b[1], b[2], 4, N, 2); });
      s += rect(78, 16, 14, 12, S, 3) + line('M85 16 V9', N, 3) + rect(77, 5, 16, 3.5, N, 2);
      [20, 66].forEach(function (x) {
        s += rect(x, 36, 4, 32, N, 1);
        [40, 46, 52, 58, 64].forEach(function (y) { s += circ(x + 2, y, 1, W); });
      });
      return s;
    },
    ship: function (t, p) {
      return path('M50 6 C64 22 68 40 68 60 V92 H32 V60 C32 40 36 22 50 6 Z', t) + rect(38, 62, 24, 20, W, 3) + rect(40, 64, 20, 5, N, 1, ' opacity=".5"');
    },
    barometer: function (t, p) {
      var s = circ(50, 50, 44, '#9A6B3C') + circ(50, 50, 36, W);
      for (var a = -120; a <= 120; a += 20) { var r = a * Math.PI / 180; s += line('M' + (50 + 28 * Math.sin(r)).toFixed(1) + ' ' + (50 - 28 * Math.cos(r)).toFixed(1) + ' L' + (50 + 34 * Math.sin(r)).toFixed(1) + ' ' + (50 - 34 * Math.cos(r)).toFixed(1), N, 2); }
      return s + line('M50 50 L30 34', t, 4) + circ(50, 50, 4, N);
    },
    /* a bank of cells in a case, its + post on the left and its - post on the right, each marked in white on the post */
    battery: function (t, p) {
      return rect(8, 34, 84, 54, N, 6) + [0, 1, 2].map(function (i) { return rect(14 + i * 26, 42, 22, 38, t, 3) + rect(14 + i * 26, 42, 22, 9, p, 3); }).join('') +
        rect(12, 14, 26, 22, S, 3) + rect(62, 14, 26, 22, S, 3) +
        line('M19 25 h12 M25 19 v12', W, 4) + line('M69 25 h12', W, 4);
    },
    /* a round gauge: a navy rim, a scale from lower left to lower right with a green run and a red end, a needle */
    dial_gauge: function (t, p) {
      var s = circ(50, 50, 44, N) + circ(50, 50, 37, W);
      for (var a = 135; a <= 405; a += 45) { var r = a * Math.PI / 180; s += line('M' + (50 + 31 * Math.cos(r)).toFixed(1) + ' ' + (50 + 31 * Math.sin(r)).toFixed(1) + ' L' + (50 + 36 * Math.cos(r)).toFixed(1) + ' ' + (50 + 36 * Math.sin(r)).toFixed(1), N, 2.5); }
      return s + arcs(50, 50, [24], 140, 265, GOOD, 6) + arcs(50, 50, [24], 330, 400, RED, 6) + line('M50 50 L68 30', t, 5) + circ(50, 50, 5, N) + rect(38, 66, 24, 8, p, 2);
    },
    /* an enclosure with its lid off: a strip of screw terminals, a wire to each from above and below */
    terminal_box: function (t, p) {
      var s = rect(6, 10, 88, 80, N, 7) + rect(12, 16, 76, 68, p, 3);
      for (var i = 0; i < 5; i++) {
        var x = 18 + i * 14;
        s += line('M' + (x + 4) + ' 16 V42 M' + (x + 4) + ' 84 V58', i % 2 ? S : A, 3) + rect(x - 1, 42, 10, 16, t, 2) + circ(x + 4, 50, 3, N);
      }
      return s;
    },
    /* a machine's rating plate: a screwed-on steel plate, a heading line and rows of data in two columns */
    type_plate: function (t, p) {
      return rect(6, 20, 88, 60, N, 6) + rect(10, 24, 80, 52, '#C9D1DC', 4) + circ(17, 31, 3, S) + circ(83, 31, 3, S) + circ(17, 69, 3, S) + circ(83, 69, 3, S) +
        line('M28 34 h44', t, 5) + line('M18 46 h22 M46 46 h34 M18 56 h22 M46 56 h28 M18 66 h22 M46 66 h34', N, 3.5, ' opacity=".75"');
    },
    /* a red mushroom-head stop and a green flat-cap start on their bases: two buttons never drawn alike */
    stop_button: function (t, p) {
      return rect(20, 66, 60, 24, N, 4) + rect(40, 52, 20, 16, S) + path('M18 54 a32 28 0 0 1 64 0 Z', RED) + line('M30 46 a22 20 0 0 1 20 -12', W, 4, ' opacity=".7"');
    },
    start_button: function (t, p) {
      return rect(20, 66, 60, 24, N, 4) + rect(30, 38, 40, 28, GOOD, 8) + rect(26, 62, 48, 6, S, 2) + line('M40 46 h20', W, 4, ' opacity=".7"');
    },
    wind: function (t, p) { return line('M8 36 H62 a12 12 0 1 0 -12 -12 M8 54 H80 a12 12 0 1 1 -12 12 M8 72 H50', t, 7); },
    /* electronics: one view (front or side), the body in its tone, steel leads and fixings, navy for shade and fixings, white for marks */
    resistor: function (t, p) {
      return line('M3 50 H26 M74 50 H97', S, 5) + path('M24 36 q0 -8 10 -8 h32 q10 0 10 8 v28 q0 8 -10 8 h-32 q-10 0 -10 -8 z', p, ' stroke="' + N + '" stroke-width="4"') +
        rect(34, 29, 7, 42, N, 1) + rect(46, 29, 7, 42, A, 1) + rect(58, 29, 7, 42, RED, 1) + rect(70, 33, 3, 34, t, 1);
    },
    circuit_board: function (t, p) {
      return rect(8, 14, 84, 72, t, 7) + rect(8, 14, 84, 10, N, 6, ' opacity=".2"') + rect(34, 34, 28, 28, N, 3) + rect(40, 40, 16, 16, S, 2) +
        [0, 1, 2, 3].map(function (i) { return rect(37 + i * 7, 29, 3, 6, W, 1) + rect(37 + i * 7, 62, 3, 6, W, 1) + rect(29, 37 + i * 7, 6, 3, W, 1) + rect(62, 37 + i * 7, 6, 3, W, 1); }).join('') +
        line('M14 30 H28 V44 H20 M14 70 H34 M72 30 H86 M66 54 H80 V74 H58 M72 44 H86', W, 3, ' opacity=".85"') +
        circ(16, 22, 3, A) + circ(84, 78, 3, A) + circ(14, 78, 3, A) + rect(72, 58, 12, 8, A, 2);
    },
    motor: function (t, p) {
      var s = rect(8, 74, 70, 8, N, 2) + rect(30, 16, 18, 10, N, 2) + rect(14, 24, 58, 52, t, 8) + rect(70, 30, 8, 40, N, 3) + rect(78, 45, 16, 10, S, 2) + rect(14, 24, 8, 52, N, 4, ' opacity=".28"');
      for (var i = 0; i < 4; i++) s += rect(28 + i * 10, 30, 4, 40, N, 2, ' opacity=".3"');
      return s;
    },
    generator: function (t, p) {
      return T.motor(t, p).replace('<rect x="78"', '<rect x="80"') + path('M52 36 L42 52 H50 L46 66 L60 48 H52 Z', A);
    },
    transformer: function (t, p) {
      return rect(14, 12, 72, 14, N, 3) + rect(14, 74, 72, 14, N, 3) + rect(40, 24, 20, 52, S) +
        rect(14, 26, 26, 48, t, 7) + rect(60, 26, 26, 48, t, 7) +
        [0, 1, 2, 3, 4].map(function (i) { return line('M16 ' + (33 + i * 9) + ' H38 M62 ' + (33 + i * 9) + ' H84', W, 2.6, ' opacity=".75"'); }).join('') +
        line('M27 12 V3 M73 12 V3', S, 4);
    },
    switchgear: function (t, p) {
      return rect(18, 6, 64, 88, t, 5) + rect(18, 6, 64, 10, N, 5, ' opacity=".25"') + rect(26, 22, 48, 20, W, 3) + line('M32 36 l8 -8 l6 5 l12 -9', t, 3) +
        circ(34, 54, 4.5, LED) + circ(50, 54, 4.5, A) + circ(66, 54, 4.5, RED) +
        rect(30, 64, 40, 22, N, 4) + rect(46, 68, 8, 14, S, 2) + line('M50 70 V62', W, 4);
    },
    lamp: function (t, p) {
      return line('M50 4 V10 M14 22 l5 5 M86 22 l-5 5 M6 50 h6 M88 50 h6', A, 4) + path('M50 14 a26 26 0 0 1 14 48 v6 h-28 v-6 a26 26 0 0 1 14 -48 z', '#FFF1BF', ' stroke="' + N + '" stroke-width="4" stroke-linejoin="round"') +
        line('M43 62 V48 Q50 34 57 48 V62', A, 3.5) + rect(36, 70, 28, 8, S, 2) + rect(38, 78, 24, 7, N, 2) + rect(44, 85, 12, 7, N, 3);
    },
    /* office and project: the same flat view, a panel or a sheet in the tone with white marks */
    chart: function (t, p) {
      return line('M14 10 V86 H92', N, 4) + rect(24, 52, 14, 34, t, 2) + rect(44, 36, 14, 50, t, 2) + rect(64, 22, 14, 64, t, 2) +
        line('M20 44 L40 30 L58 38 L86 12', A, 4) + circ(86, 12, 4.5, A);
    },
    money: function (t, p) {
      return rect(6, 12, 72, 44, t, 6) + rect(6, 12, 72, 8, N, 5, ' opacity=".25"') + line('M18 34 h12 M54 34 h12', W, 4, ' opacity=".85"') + circ(42, 34, 10, W) +
        [0, 1, 2].map(function (k) { var y = 86 - k * 11; return '<ellipse cx="66" cy="' + y + '" rx="28" ry="9" fill="' + A + '" stroke="' + N + '" stroke-width="3"/>'; }).join('') +
        line('M44 74 q22 6 44 0', N, 3, ' opacity=".55"');
    },
    team: function (t, p) {
      return circ(22, 34, 11, S) + path('M6 72 V62 a16 16 0 0 1 32 0 V72 Z', S) + circ(78, 34, 11, S) + path('M62 72 V62 a16 16 0 0 1 32 0 V72 Z', S) +
        circ(50, 30, 14, N) + path('M26 90 V72 a24 22 0 0 1 48 0 V90 Z', t) + path('M42 56 l8 10 l8 -10', 'none', ' stroke="' + W + '" stroke-width="3" opacity=".7"');
    },
    meeting: function (t, p) {
      return path('M8 14 h50 a6 6 0 0 1 6 6 v28 a6 6 0 0 1 -6 6 h-30 l-12 12 v-12 h-8 a6 6 0 0 1 -6 -6 v-28 a6 6 0 0 1 6 -6 z', t) + line('M18 26 h30 M18 38 h20', W, 4, ' opacity=".85"') +
        path('M44 46 h40 a6 6 0 0 1 6 6 v24 a6 6 0 0 1 -6 6 h-4 v12 l-12 -12 h-24 a6 6 0 0 1 -6 -6 v-24 a6 6 0 0 1 6 -6 z', N, ' opacity=".9"') + circ(54, 64, 3.5, W) + circ(66, 64, 3.5, W) + circ(78, 64, 3.5, W);
    },
    clock: function (t, p) {
      var s = circ(50, 50, 44, N) + circ(50, 50, 36, W);
      for (var i = 0; i < 12; i++) { var a = i * Math.PI / 6, r1 = i % 3 ? 30 : 27; s += line('M' + (50 + r1 * Math.sin(a)).toFixed(1) + ' ' + (50 - r1 * Math.cos(a)).toFixed(1) + ' L' + (50 + 33 * Math.sin(a)).toFixed(1) + ' ' + (50 - 33 * Math.cos(a)).toFixed(1), t, i % 3 ? 2.5 : 4); }
      return s + line('M50 50 V26', N, 5) + line('M50 50 L68 60', t, 5) + circ(50, 50, 4.5, N);
    },
    email: function (t, p) {
      return rect(6, 22, 88, 60, t, 7) + path('M8 28 L50 58 L92 28', 'none', ' stroke="' + W + '" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"') + line('M10 78 L38 52 M90 78 L62 52', W, 3, ' opacity=".5"') + circ(84, 24, 10, A, ' stroke="' + W + '" stroke-width="3.5"');
    },
    folder: function (t, p) {
      return path('M8 24 a6 6 0 0 1 6 -6 h24 l8 9 h40 a6 6 0 0 1 6 6 v46 a6 6 0 0 1 -6 6 h-72 a6 6 0 0 1 -6 -6 z', N, ' opacity=".35"') + rect(18, 30, 62, 40, W, 3, ' stroke="' + N + '" stroke-width="3"') + line('M26 42 h38 M26 52 h30', t, 3.5) +
        path('M6 44 a6 6 0 0 1 6 -6 h76 a6 6 0 0 1 6 7 l-5 38 a6 6 0 0 1 -6 5 h-66 a6 6 0 0 1 -6 -5 z', t);
    },
    contract: function (t, p) {
      return path('M16 6 h46 l18 18 v70 h-64 z', W, ' stroke="' + N + '" stroke-width="4" stroke-linejoin="round"') + path('M62 6 v18 h18', 'none', ' stroke="' + N + '" stroke-width="4"') +
        line('M26 36 h38 M26 47 h42', t, 4) + path('M26 74 q8 -14 12 -2 t10 -4 t10 0', 'none', ' stroke="' + N + '" stroke-width="3.5" stroke-linecap="round"') + circ(68, 76, 11, A, ' stroke="' + N + '" stroke-width="3"') + path('M62 85 l-4 12 l10 -5 l10 5 l-4 -12', RED);
    },
    /* the ship, in side view: its hull, a boat to leave it by, what burns, what floats */
    hull: function (t, p) {
      return path('M4 44 H96 L84 80 Q82 86 76 86 H20 Q14 86 12 80 Z', N) + path('M7 56 H93 L89 68 H11 Z', t) + rect(16, 26, 46, 18, S, 2) + rect(24, 14, 22, 12, S, 2) +
        rect(20, 31, 6, 6, W, 1) + rect(30, 31, 6, 6, W, 1) + rect(40, 31, 6, 6, W, 1) + rect(52, 31, 6, 6, W, 1) + rect(28, 17, 14, 5, W, 1) + path('M2 90 q12 -8 24 0 t24 0 t24 0 t24 0', 'none', ' stroke="' + t + '" stroke-width="4" stroke-linecap="round"');
    },
    lifeboat: function (t, p) {
      return circ(50, 10, 5, 'none', ' stroke="' + A + '" stroke-width="4"') + line('M50 15 V28', N, 4) + path('M4 54 H96 L88 72 Q84 80 74 80 H26 Q16 80 10 70 Z', t) +
        path('M18 54 Q20 30 42 28 H68 Q84 30 88 54 Z', p, ' stroke="' + N + '" stroke-width="4" stroke-linejoin="round"') +
        rect(28, 36, 12, 10, N, 2) + rect(46, 36, 12, 10, N, 2) + rect(64, 36, 12, 10, N, 2) + line('M12 64 H90', W, 3, ' opacity=".8"') + rect(90, 60, 6, 12, S, 2);
    },
    fire: function (t, p) {
      return path('M50 4 C56 22 80 34 80 62 C80 82 66 94 50 94 C34 94 20 82 20 62 C20 48 28 42 32 32 C36 42 40 44 44 40 C46 28 44 16 50 4 Z', RED) +
        path('M50 40 C56 52 68 58 68 72 C68 84 60 90 50 90 C40 90 32 84 32 72 C32 62 42 58 44 50 C46 54 48 54 50 40 Z', A) + path('M50 66 C54 72 58 74 58 80 C58 86 54 88 50 88 C46 88 42 86 42 80 C42 74 48 72 50 66 Z', W, ' opacity=".9"');
    },
    lifebuoy: function (t, p) {
      var s = circ(50, 50, 44, t) + circ(50, 50, 20, W, ' stroke="' + N + '" stroke-width="3"');
      [0, 90, 180, 270].forEach(function (a) { s += '<path transform="rotate(' + a + ' 50 50)" d="M40 8 a44 44 0 0 1 20 0 l-3 18 a24 24 0 0 0 -14 0 z" fill="' + W + '"/>'; });
      return s + circ(50, 50, 44, 'none', ' stroke="' + N + '" stroke-width="3.5"');
    },
    wrench: function (t, p) {
      return path('M70 6 a22 22 0 0 0 -22 30 L8 76 a9 9 0 0 0 16 16 L64 52 a22 22 0 0 0 30 -22 l-14 14 l-14 -4 l-4 -14 l14 -14 z', t) + circ(16, 84, 3.5, W);
    },
    question: function (t, p) { return circ(50, 50, 42, t) + '<text x="50" y="66" text-anchor="middle" font-size="48" font-weight="800" fill="' + W + '">?</text>'; }
  };

  var ALIAS = {
    probe: 'sensor', 'temperature sensor': 'sensor', plc: 'controller', 'local controller': 'controller', panel: 'controller',
    monitor: 'screen', display: 'screen', 'alarm system': 'screen', ams: 'screen', workstation: 'pc', computer: 'pc', 'office pc': 'pc',
    'access point': 'wifi', 'wi-fi': 'wifi', 'crew wifi': 'wifi', dome: 'vsat', antenna: 'vsat', 'sat dish': 'vsat',
    geo: 'satellite', leo: 'constellation', 'mobile mast': 'mast', 'cell tower': 'mast', shore: 'office', company: 'office', maker: 'office',
    internet: 'globe', virus: 'malware', ransomware: 'malware', 'main engine': 'engine', gps: 'gnss', 'gyro compass': 'gyro', arpa: 'radar',
    'wall socket': 'socket', crew: 'person', officer: 'person', pm: 'manager', 'project manager': 'manager',
    lock: 'padlock', lockout: 'padlock', isolate: 'padlock', ventilation: 'fan', blower: 'fan', 'gas detector': 'detector', 'gas meter': 'detector',
    entry: 'manhole', hatch: 'manhole', report: 'document', paper: 'document', 'change request': 'change', schedule: 'plan',
    'cable tester': 'tester', 'patch cable': 'cable', 'hand radio': 'attendant', standby: 'attendant',
    'three-way valve': 'three_way', '3-way valve': 'three_way', 'thermostatic valve': 'three_way', 'mixing valve': 'three_way',
    'heat exchanger': 'cooler', 'ht cooler': 'cooler', 'lt cooler': 'cooler', 'central cooler': 'cooler', 'plate cooler': 'cooler',
    'oil cooler': 'cooler', 'diesel engine': 'engine', 'expansion tank': 'tank', 'cooling pump': 'pump',
    'battery bank': 'battery', cell: 'battery', cells: 'battery', accumulator: 'battery', ups: 'battery', 'pressure gauge': 'dial_gauge',
    gauge: 'dial_gauge', meter: 'dial_gauge', 'junction box': 'terminal_box', terminals: 'terminal_box', 'terminal strip': 'terminal_box',
    nameplate: 'type_plate', 'name plate': 'type_plate', 'rating plate': 'type_plate', 'motor plate': 'type_plate',
    stop: 'stop_button', 'stop button': 'stop_button', 'emergency stop': 'stop_button', start: 'start_button', 'start button': 'start_button',
    'cargo compressor': 'compressor', 'bog compressor': 'compressor', 'boil-off gas compressor': 'compressor', 'gas compressor': 'compressor',
    'vapour compressor': 'compressor', 'vapor compressor': 'compressor', 'reliquefaction compressor': 'compressor',
    'loading arm': 'loading_arm', 'marine loading arm': 'loading_arm', 'cargo arm': 'loading_arm', 'hard arm': 'loading_arm',
    pipeline: 'pipe', header: 'pipe', 'liquid header': 'pipe', 'vapour header': 'pipe', 'vapor header': 'pipe', 'liquid line': 'pipe',
    'vapour line': 'pipe', 'vapor line': 'pipe', 'cargo line': 'pipe', crossover: 'pipe', 'spray line': 'pipe', 'condensate line': 'pipe',
    pcb: 'circuit_board',
    'circuit board': 'circuit_board',
    board: 'circuit_board',
    'electric motor': 'motor',
    'pump motor': 'motor',
    drive: 'motor',
    genset: 'generator',
    alternator: 'generator',
    'emergency generator': 'generator',
    trafo: 'transformer',
    switchboard: 'switchgear',
    'main switchboard': 'switchgear',
    'breaker panel': 'switchgear',
    'distribution board': 'switchgear',
    light: 'lamp',
    bulb: 'lamp',
    'light bulb': 'lamp',
    resistance: 'resistor',
    graph: 'chart',
    'report chart': 'chart',
    budget: 'money',
    cost: 'money',
    costs: 'money',
    cash: 'money',
    funding: 'money',
    price: 'money',
    staff: 'team',
    group: 'team',
    people: 'team',
    'crew team': 'team',
    workshop: 'meeting',
    'review meeting': 'meeting',
    discussion: 'meeting',
    call: 'meeting',
    time: 'clock',
    deadline: 'clock',
    duration: 'clock',
    timer: 'clock',
    mail: 'email',
    'e-mail': 'email',
    message: 'email',
    files: 'folder',
    archive: 'folder',
    records: 'folder',
    agreement: 'contract',
    order: 'contract',
    'purchase order': 'contract',
    'vessel hull': 'hull',
    'ship hull': 'hull',
    'dry dock': 'hull',
    'life boat': 'lifeboat',
    'survival craft': 'lifeboat',
    flame: 'fire',
    'fire in the room': 'fire',
    'life buoy': 'lifebuoy',
    lifering: 'lifebuoy',
    spanner: 'wrench',
    tool: 'wrench',
    repair: 'wrench',
    maintenance: 'wrench',
    'nautical chart': 'ecdis',
    condenser: 'cooler', 'cargo condenser': 'cooler', vaporizer: 'cooler', vaporiser: 'cooler', 'cargo heater': 'cooler'
  };

  function find(is) {
    var k = String(is || '').toLowerCase().trim();
    if (T[k]) return k;
    if (ALIAS[k]) return ALIAS[k];
    return null;
  }

  window.N2THINGS = {
    draw: function (is, tone) { var k = find(is) || 'question'; return T[k](tone, pale(tone)); },
    has: function (is) { return !!find(is); },
    find: find,
    list: function () { return Object.keys(T).filter(function (k) { return k !== 'question'; }); },
    pale: pale
  };
})();
