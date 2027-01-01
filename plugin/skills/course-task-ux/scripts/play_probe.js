/* play_probe.js - what a checker asks of a played question (gb_play.js), for play_check.py and review_sheets.mjs.
   __play.spill()          words cut off, off the screen or too small, as [sentence]
   __play.answer(good)     the question on show played the right or the wrong way: {ok, said, head} or {error}
   __play.next()           its own button, on to the next question */
window.__play = (() => {
  const P = window.GBPlay, nap = (t) => new Promise((r) => setTimeout(r, t));
  /* words cut off or running out of their box, and words off the frame */
  const spill = () => {
    const tk = P.now && P.now.tk, bad = [];
    if (!tk) { return bad; }
    const F = tk.getBoundingClientRect(), k = F.width / tk.offsetWidth;
    tk.querySelectorAll('*').forEach((n) => {
      const own = [...n.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim()), r = n.getBoundingClientRect();
      if (!own || !r.width || getComputedStyle(n).visibility === 'hidden' || n.closest('.ring,.drawn,.mp-stage')) { return; }
      const say = (w) => bad.push(w + ': ' + n.textContent.trim().slice(0, 40));
      if (r.left < F.left - 2 || r.right > F.right + 2 || r.top < F.top - 2 || r.bottom > F.bottom + 2) { const s = n.closest('.scroll'); if (!s) { say('off the screen'); } }
      const st = n.closest('.stage'), S = st && st.getBoundingClientRect();
      if (S && getComputedStyle(st).overflowY === 'hidden' && !n.closest('.scroll') && (r.top < S.top - 2 || r.bottom > S.bottom + 2)) { say('cut at the edge of the stage'); }
      if (!n.closest('svg') && (n.scrollWidth > n.clientWidth + 2) && n.clientWidth && getComputedStyle(n).display !== 'inline') { say('too wide for its box'); }
      const px = parseFloat(getComputedStyle(n).fontSize) * (n.closest('svg') ? r.height / Math.max(1, n.getBBox ? n.getBBox().height : r.height) / k : 1);
      if (px < 15) { say('small words (' + px.toFixed(0) + ' px)'); }
    });
    /* a button is cut as soon as its box is, its words still whole */
    tk.querySelectorAll('.stage button').forEach((n) => {
      const st = n.closest('.stage'), S = st.getBoundingClientRect(), r = n.getBoundingClientRect();
      if (r.width && !n.closest('.scroll,.mp-stage') && getComputedStyle(st).overflowY === 'hidden' && (r.bottom > S.bottom + 2 || r.right > S.right + 2 || r.left < S.left - 2 || r.top < S.top - 2)) { bad.push('a button cut at the edge of the stage: ' + n.textContent.trim().slice(0, 40)); }
      if (r.width && n.scrollWidth > n.clientWidth + 2) { bad.push('words wider than their button: ' + n.textContent.trim().slice(0, 40)); }
    });
    tk.querySelectorAll('.trail li').forEach((n) => { if (n.scrollHeight > n.clientHeight + 2) { bad.push('taller than its box: ' + n.textContent.trim().slice(0, 40)); } });
    const b = tk.querySelector('.brief'), h = tk.querySelector('.b-help');
    if (b && b.scrollHeight > b.clientHeight + 2) { bad.push('the brief is taller than the screen'); }
    return [...new Set(bad)].slice(0, 6);
  };
  /* a page that waits for the class debrief: the right answer in what a wrong one is told, or in the line that is kept */
  const told = (now) => {
    if (now.ui.open() || P.last.ok) { return []; }
    const d = now.task.data, all = d.parts || [], part = now.task.engine === 'parts', places = now.task.engine === 'showme' && (d.one || d.any);
    const names = part ? all.filter((x) => x.ok).map((x) => x.w) : places ? all.filter((x) => !x.decoy && !x.got).map((x) => x.name) : [];
    const others = part ? all.filter((x) => !x.ok).map((x) => x.w) : all.filter((x) => x.decoy).map((x) => x.name);
    const words = [...now.tk.querySelectorAll('.r-head,.r-what,.r-list')].map((x) => x.textContent).concat(P.last.said || '').join(' | ').toLowerCase();
    return names.filter((x) => words.includes(x.toLowerCase()) && !others.some((o) => o.toLowerCase().includes(x.toLowerCase()))).concat(/, it is \d/.test(words) ? ['the real values'] : [])
      .map((x) => 'the right answer is told before the class debrief: ' + x.slice(0, 40));
  };
  async function answer(good, speed) {
    const now = P.now, was = P.speed, seen = []; let bad = ''; P.speed = speed || 40;
    /* the page as it is filled, just before its button is pressed: an answer can push something out that was whole at the start */
    const look = (e) => { if (e.composedPath().some((n) => n.classList && n.classList.contains('go'))) { seen.push(...spill()); } };
    window.addEventListener('click', look, true);
    try { await Promise.race([now.engine.play(good), nap(20000)]); } catch (e) { bad = String(e.stack || e).slice(0, 300); }
    for (let i = 0; i < 200 && !now.ui.ended(); i++) { await nap(25); }
    await nap(20); P.speed = was; window.removeEventListener('click', look, true);
    return now.ui.ended() ? { ok: P.last.ok, said: P.last.said, head: now.tk.querySelector('.r-head').textContent, spill: [...new Set(seen.concat(told(now)))] } : { error: bad || 'the question could not be finished' };
  }
  return { spill, answer, next: () => { P.now.tk.querySelector('.go').click(); return true; } };
})();
