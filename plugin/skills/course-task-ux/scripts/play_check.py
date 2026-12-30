# -*- coding: utf-8 -*-
"""play_check - play every question of a module's set pages in a hidden browser, all right and then all wrong, and say what broke.

    python play_check.py <module folder or set page.html> [--shots <folder>] [--only q01,q02]

A question passes when its engine can be finished from the screen, says right for the right way and wrong for the wrong way,
keeps its words inside their boxes on the tablet and on a wide window, opens its picture full screen, and is counted in the set's own report (gb-task-done). --shots also writes
one contact sheet per state: start, right, wrong. Only pages with body data-frame="play" are played.
A practical or a simulator run (data-frame="job") is walked too: every step marked, everything recorded, signed, handed in."""
from __future__ import annotations

import argparse
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "course-factory", "compile", "scripts"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "course-factory", "scripts"))
import drawing_check  # noqa: E402
from measure_slides import find_browser  # noqa: E402

PROBE = io.open(os.path.join(HERE, "play_probe.js"), encoding="utf-8").read()
# every picture opens full screen and closes again (gb_deck.js): by a tap on it, or - where a tap on it is the answer - by the
# button beside the help, which never lies on the picture; and a tap that answers never opens it
SEE = r"""<script>window.__see = async (root, pics, hold, button) => {
  const bad = [], nap = (t) => new Promise((r) => setTimeout(r, t)), z = () => { const b = document.querySelector('.gbz'); return !!b && !b.hidden; };
  for (const p of pics) {
    const R = p.getBoundingClientRect(), W = hold.getBoundingClientRect(); if (R.width < 64 || R.height < 64) { continue; }
    let on = null, free = 0;
    for (let i = 1; i < 12; i++) { for (let k = 1; k < 12; k++) {
      const x = Math.max(R.left, W.left) + (Math.min(R.right, W.right) - Math.max(R.left, W.left)) * i / 12, y = Math.max(R.top, W.top) + (Math.min(R.bottom, W.bottom) - Math.max(R.top, W.top)) * k / 12;
      const n = root.elementFromPoint(x, y); if (n && (p.contains(n) || n.matches('.scrim'))) { free++; on = on || n; }
    } }
    if (p.matches('.hit')) {
      if (!button) { bad.push('the picture it is answered on has no way to the full screen'); continue; }
      const B = button.getBoundingClientRect(); if (B.right > W.left + 1 || B.width < 40 || B.bottom > innerHeight + 1) { bad.push('the full-screen button lies on the picture, or off the screen'); }
      on = button;
    } else if (!on) { continue; }                                     /* wholly under the task's own cards: a backdrop */
    on.dispatchEvent(new MouseEvent('click', { bubbles: true, composed: true, cancelable: true })); await nap(30);
    if (!z()) { bad.push('its picture does not open full screen'); } else { window.GBZoom.close(); await nap(30); if (z()) { bad.push('the full-screen picture does not close'); } }
  }
  return bad;
};</script>"""
DRIVER = "<script>" + PROBE + "</script>" + SEE + r"""<script>(async () => {
  const Q = JSON.parse('%s'), P = window.GBPlay, out = [], nap = (t) => new Promise((r) => setTimeout(r, t));
  const until = async (f, t) => { for (let i = 0; i < (t || 400); i++) { if (f()) { return true; } await nap(25); } return false; };
  const show = () => { const n = document.createElement('pre'); n.id = 'play-check'; n.textContent = JSON.stringify(out); document.body.appendChild(n); };
  const dock = () => document.getElementById('go');
  let report = null;
  window.addEventListener('message', (e) => { if (e.data && e.data.type === 'gb-task-done') { report = e.data; } });
  window.addEventListener('error', (e) => out.push({ id: 'page', bad: e.message + ' @' + e.lineno }));
  window.addEventListener('unhandledrejection', (e) => out.push({ id: 'page', bad: String(e.reason && e.reason.stack || e.reason).slice(0, 300) }));
  await until(() => document.readyState === 'complete', 200); await nap(60);
  let last = null; if (Q.shot !== 'start') { P.speed = Q.speed; }
  for (let n = 0; n < 400 && !report; n++) {
    await until(() => report || (P.now && P.now !== last) || (dock() && dock().offsetWidth && !P.now), 20);
    if (report) { break; }
    if (!P.now || P.now === last) { if (dock()) { const role = dock().disabled && document.querySelector('.roles [data-role]'); if (role) { role.click(); } dock().click(); } await nap(60); continue; }
    const now = last = P.now, id = now.task.id, rec = { id, engine: now.task.engine };
    rec.spill = window.__play.spill();
    if (!Q.shot) {
      const r = [...document.querySelectorAll('.gbp')].find((x) => !x.hidden).shadowRoot;
      rec.spill.push(...await window.__see(r, [...r.querySelectorAll('.photo:not(.live,.none)')], r.querySelector('.hold'), r.querySelector('.b-see')));
    }
    if (Q.shot === 'start') { document.title = 'ready'; return; }
    const did = await window.__play.answer(Q.right, Q.speed);
    if (did.error) { rec.bad = did.error; out.push(rec); break; }
    rec.ok = P.last.ok; rec.said = P.last.said; rec.spill = [...new Set([...rec.spill, ...(did.spill || []), ...window.__play.spill()])]; out.push(rec);
    if (Q.shot) { document.title = 'ready'; return; }
    await nap(60); window.__play.next();
    await nap(40);
  }
  out.push({ id: 'report', ok: report && report.ok, total: report && report.total, items: report && (report.items || []).length }); show();
})();</script></body>"""


# a practical or a simulator run (body data-frame="job"): every step marked, everything recorded, signed and handed in
JOB = SEE + r"""<script>(async () => {
  const Q = JSON.parse('%s'), out = { bad: [], seen: 0 }, nap = (t) => new Promise((r) => setTimeout(r, t)), $ = (s, r) => [...(r || document).querySelectorAll(s)];
  window.addEventListener('error', (e) => out.bad.push(e.message + ' @' + e.lineno));
  if (document.readyState !== 'complete') { await new Promise((r) => window.addEventListener('load', r)); } await nap(80);
  const go = document.getElementById('simGo'), side = document.querySelector('.jb-side');
  const stop = () => { out.seen++; return Q.stop === out.seen - 1; };
  const look = (name) => {
    const s = document.querySelector('.sim-scr.on'), F = document.body.getBoundingClientRect();
    if (s.scrollHeight > s.clientHeight + 2) { out.bad.push(name + ': taller than the screen by ' + (s.scrollHeight - s.clientHeight) + ' px'); }
    if (side.scrollHeight > side.clientHeight + 2) { out.bad.push(name + ': the panel at the left is taller than the screen'); }
    const safe = document.querySelector('.jb-safe'); if (safe && safe.scrollHeight > safe.clientHeight + 2) { out.bad.push(name + ': the safety lines do not fit the panel'); }
    $('*', document.body).forEach((n) => {
      const own = [...n.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim()), r = n.getBoundingClientRect();
      if (own && r.width && r.right > F.right + 2) { out.bad.push(name + ': off the screen: ' + n.textContent.trim().slice(0, 40)); }
      if (n.closest('figcaption,.sim-step:not(.now)')) { return; }      /* cut on purpose: a credit line, a step that opens with a tap */
      if (own && r.width && n.clientWidth && n.scrollWidth > n.clientWidth + 2 && getComputedStyle(n).display !== 'inline') { out.bad.push(name + ': too wide for its box: ' + n.textContent.trim().slice(0, 40)); }
    });
  };
  const fill = (f) => {
    const k = f.dataset.kind, pad = (c) => $('.jb-pad button', f).find((b) => b.textContent === c).click();
    if (k === 'number') { (Q.right || !f.dataset.hi ? String(f.dataset.lo || f.dataset.hi || 1) : String(+f.dataset.hi + 1)).split('').forEach((c) => pad(c === '-' ? '±' : c)); }
    else if (k === 'text') { const x = f.querySelector('textarea'); x.value = 'As we found it at the equipment.'; x.dispatchEvent(new Event('input')); }
    else if (k === 'time') { f.querySelector('.sim-stamp').click(); }
    else { const o = $('.sim-opt', f); o[Q.right ? 0 : o.length - 1].click(); }
  };
  walk: {
    look('the briefing'); if (Q.stop < 0) { out.bad.push(...await window.__see(document, $('.bench-photo img').filter((n) => n.offsetWidth), document.body, null)); }
    if (stop()) { break walk; } go.click(); await nap(30);
    const steps = $('.sim-step');
    for (let i = 0; i < steps.length; i++) {
      const now = document.querySelector('.sim-step.now'); if (!now || $('.sim-step .sim-yes').filter((n) => n.offsetWidth).length !== 1) { out.bad.push('step ' + (i + 1) + ': not one step open'); break; }
      look('step ' + (i + 1));
      const say = now.querySelector('.sim-do').getBoundingClientRect(), btn = now.querySelector('.sim-yes').getBoundingClientRect(), box = now.getBoundingClientRect(), list = now.parentNode.getBoundingClientRect();
      if (say.bottom > btn.top + 1) { out.bad.push('step ' + (i + 1) + ': its button lies on its words'); }
      if (box.top < list.top - 2 || box.bottom > list.bottom + 2) { out.bad.push('step ' + (i + 1) + ': open and not whole in sight'); }
      if (stop()) { break walk; } now.querySelector(Q.right || i ? '.sim-yes' : '.sim-no').click(); await nap(420);
    }
    go.click(); await nap(30);
    for (let i = 0; i < 40 && document.body.dataset.part === 'simRep'; i++) {
      const fs = () => $('#simRep .sim-f.now').filter((f) => f.offsetWidth);
      if (!go.disabled) { out.bad.push('record ' + (i + 1) + ': goes on without an answer'); }
      if (stop()) { fs().slice(0, 1).forEach(fill); break walk; }
      for (let k = 0; k < fs().length; k++) { fill(fs()[k]); } look('record ' + (i + 1));
      if (go.disabled) { out.bad.push('record ' + (i + 1) + ': answered and still closed'); break; } go.click(); await nap(30);
    }
    if (document.body.dataset.part === 'simSign') {
      const open = document.querySelector('#signOpen');
      if (open) { look('the hand-over'); if ($('#signMarks .sim-f').some((f) => f.offsetWidth)) { out.bad.push('the marking shows before the instructor opens it'); } open.click(); await nap(30); if ($('#simBack').some((b) => b.offsetWidth)) { out.bad.push('the marking is open and the trainee can still go back'); } }
      look('the sign-off'); $('#simSign .sim-f').forEach(fill); if (stop()) { break walk; } go.click(); await nap(30); }
    look('handed in'); stop(); out.last = window.GB_SIM_LAST || null;
  }
  if (Q.stop < 0) { const n = document.createElement('pre'); n.id = 'play-check'; n.textContent = JSON.stringify(out); document.body.appendChild(n); }
})();</script></body>"""


def browser(exe, prof, args):
    return subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--allow-file-access-from-files",
                           "--user-data-dir=" + prof] + args, capture_output=True, timeout=150).stdout.decode("utf-8", "replace")


SIZES = [(1280, 800), (1907, 980)]                      # the page on the tablet, and in a browser on a wide screen
WIN = list(SIZES)                                       # the windows that give pages of those sizes
WAYS = [(True, 0), (False, 0), (False, 1)]              # right and wrong on the tablet, and wrong, the fuller end screen, on the wide one
CHUNK = 7                                               # questions to one browser: a long set is played in pieces side by side


def ids_of(page, only=None):
    return [i for i in re.findall(r'data-script="([^"]+)" data-mech', io.open(page, encoding="utf-8").read()) if not only or i in only]


def copy_of(page, tag, **q):
    """the page with the driver in it, beside the page (its assets are relative)"""
    q = dict({"right": True, "speed": 40, "shot": ""}, **q)
    src = io.open(page, encoding="utf-8").read()
    only = q.pop("only", None)
    if only:
        src = re.sub(r'<section class="scr[^"]*" data-script="([^"]+)".*?</section>', lambda m: m.group(0) if m.group(1) in only else "", src, flags=re.S)
    dest = os.path.join(os.path.dirname(page), "_play_%d_%s_%s" % (os.getpid(), tag, os.path.basename(page)))
    io.open(dest, "w", encoding="utf-8").write(src.replace("</body>", DRIVER.replace("'%s'", json.dumps(json.dumps(q)), 1), 1))
    return dest


def pages_of(where, frame="play"):
    files = [where] if os.path.isfile(where) else [os.path.join(d, f) for d, _, fs in os.walk(where) for f in fs if f.endswith(".html") and not f.startswith("_")]
    return [f for f in sorted(files) if 'data-frame="%s"' % frame in io.open(f, encoding="utf-8").read()]


def job(exe, page, right, tmp, stop=-1, png="", win=None):
    """a practical walked to the end (what broke and what was handed in), or photographed at its stop-th screen"""
    tag = "%s%s" % ("r" if right else "w", "" if stop < 0 else stop)
    dest = os.path.join(os.path.dirname(page), "_play_%d_%s_%s" % (os.getpid(), tag, os.path.basename(page)))
    src = io.open(page, encoding="utf-8").read()
    io.open(dest, "w", encoding="utf-8").write(src.replace("</body>", JOB.replace("'%s'", json.dumps(json.dumps({"right": right, "stop": stop})), 1), 1))
    try:
        dom = browser(exe, tempfile.mkdtemp(dir=tmp), ["--window-size=%d,%d" % (win or WIN[0]), "--virtual-time-budget=60000"] +
                      (["--screenshot=" + png] if png else ["--dump-dom"]) + [Path(dest).as_uri()])
    finally:
        os.remove(dest)
    m = re.search(r'<pre id="play-check">(.*?)</pre>', dom, re.S)
    return json.loads(html.unescape(m.group(1))) if m else None


def walk(exe, page, right, tmp, only=None, win=0):
    dest = copy_of(page, "%s%d_%s" % ("r" if right else "w", win, only[0]), right=right, only=only)
    try:
        dom = browser(exe, tempfile.mkdtemp(dir=tmp), ["--window-size=%d,%d" % WIN[win], "--virtual-time-budget=900000", "--dump-dom", Path(dest).as_uri()])
    finally:
        os.remove(dest)
    m = re.search(r'<pre id="play-check">(.*?)</pre>', dom, re.S)
    return json.loads(html.unescape(m.group(1))) if m else None


def check(where, only=None):
    """[problem] of every play page under a folder, and how many questions were played"""
    exe, probs, n = find_browser(), [], 0
    pages = pages_of(where)
    if not exe:
        return ["no Chrome or Edge found: the tasks were not played"], 0
    tmp, WIN[:] = tempfile.mkdtemp(prefix="cf_play_"), [drawing_check.window_for(exe, s) for s in SIZES]
    try:
        with ThreadPoolExecutor(5) as ex:
            jobs = []
            work = [(p, r, ex.submit(job, exe, p, r, tmp)) for p in ([] if only else pages_of(where, "job")) for r in (True, False)]
            for p in pages:
                ids = ids_of(p, only)
                for part in (ids[i:i + CHUNK] for i in range(0, len(ids), CHUNK)):
                    jobs += [(p, part, r, w, ex.submit(walk, exe, p, r, tmp, part, w)) for r, w in WAYS]
        for p, right, j in work:
            name, got = "%s, done %s" % (os.path.basename(p), "well" if right else "badly"), j.result()
            n += 1
            probs += ["%s: %s" % (name, x) for x in dict.fromkeys(got["bad"])] if got else ["%s: did not finish" % name]
            if got and not got.get("last"):
                probs.append("%s: was never handed in" % name)
        for p, want, right, w, j in jobs:
            name, got = "%s, played %s%s" % (os.path.basename(p), "right" if right else "wrong", " on a wide window" if w else ""), j.result()
            if got is None:
                probs.append("%s: %s to %s did not finish" % (name, want[0], want[-1]))
                continue
            rows = [x for x in got if x["id"] not in ("page", "report")]
            n += len(rows)
            for x in got:
                if x.get("bad"):
                    probs.append("%s: %s (%s): %s" % (name, x["id"], x.get("engine"), x["bad"]))
                elif x["id"] not in ("page", "report"):
                    if x["ok"] is not right:
                        probs.append("%s: %s (%s) was judged %s - \"%s\"" % (name, x["id"], x["engine"], "right" if x["ok"] else "wrong", x.get("said")))
                    probs += ["%s: %s (%s): %s" % (name, x["id"], x["engine"], s) for s in x["spill"]]
            missing = [i for i in want if i not in [x["id"] for x in rows]]
            if missing:
                probs.append("%s: never reached %s" % (name, ", ".join(missing)))
            rep = next((x for x in got if x["id"] == "report"), {})
            if not missing and (rep.get("total") != len(want) or rep.get("ok") != (len(want) if right else 0)):
                probs.append("%s: the set reported %s of %s, not %d of %d" % (name, rep.get("ok"), rep.get("total"), len(want) if right else 0, len(want)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return probs, n


def shots(where, out, only=None, states=("start", "right", "wrong"), size=(1280, 800), cols=4, scale=.5):
    """one contact sheet per state"""
    from PIL import Image, ImageDraw
    exe, tmp = find_browser(), tempfile.mkdtemp(prefix="cf_play_")
    win = drawing_check.window_for(exe, size)
    os.makedirs(out, exist_ok=True)
    made = []

    def sheet_of(names, pngs, f):
        w, h = int(size[0] * scale), int(size[1] * scale)
        sheet = Image.new("RGB", (cols * (w + 8), -(-len(names) // cols) * (h + 24)), "white")
        d = ImageDraw.Draw(sheet)
        for n, (i, p) in enumerate(zip(names, pngs)):
            x, y = n % cols * (w + 8), n // cols * (h + 24)
            d.text((x + 2, y + 5), i, fill="black")
            if os.path.isfile(p):
                sheet.paste(Image.open(p).convert("RGB").resize((w, h), Image.LANCZOS), (x, y + 20))
        sheet.save(f, quality=84)
        made.append(f)
    try:
        for page in ([] if only else pages_of(where, "job")):      # a practical: every screen of it, in order
            count = (job(exe, page, False, tmp, win=win) or {}).get("seen", 0)
            pngs = [os.path.join(tmp, "%s_%d.png" % (Path(page).stem, k)) for k in range(count)]
            with ThreadPoolExecutor(5) as ex:
                list(ex.map(lambda k: job(exe, page, False, tmp, k, pngs[k], win), range(count)))
            sheet_of(["screen %d" % (k + 1) for k in range(count)], pngs, os.path.join(out, Path(page).stem + ".jpg"))
        for page in pages_of(where):
            ids = ids_of(page, only)
            if not ids:
                continue

            def one(job):
                i, st = job
                dest = copy_of(page, "%s_%s" % (i, st), shot=st, right=st == "right", only=[i], speed=1 if st == "start" else 40)
                png = os.path.join(tmp, "%s_%s.png" % (i, st))
                try:
                    browser(exe, tempfile.mkdtemp(dir=tmp), ["--window-size=%d,%d" % win, "--virtual-time-budget=%d" % (3500 if st == "start" else 30000), "--screenshot=" + png, Path(dest).as_uri()])
                finally:
                    os.remove(dest)
                return png
            for st in states:
                with ThreadPoolExecutor(6) as ex:
                    pngs = list(ex.map(one, [(i, st) for i in ids]))
                sheet_of(["%s %s" % (i, st) for i in ids], pngs, os.path.join(out, "%s_%s.jpg" % (Path(page).stem, st)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return made


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("where")
    ap.add_argument("--shots")
    ap.add_argument("--only")
    a = ap.parse_args(argv)
    only = [x.strip() for x in a.only.split(",")] if a.only else None
    if a.shots:
        for f in shots(os.path.abspath(a.where), os.path.abspath(a.shots), only):
            print(f)
        return 0
    probs, n = check(os.path.abspath(a.where), only)
    print("%d plays, %d problems" % (n, len(probs)))
    for p in probs:
        print("  " + p)
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
