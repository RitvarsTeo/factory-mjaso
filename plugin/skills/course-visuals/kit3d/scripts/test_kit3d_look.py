#!/usr/bin/env python3
"""test_kit3d_look.py - what the 3D kit shows: names as numbered pins with a list, a few names as dark words on a leader,
quiet buttons, the soft ground, the detailed tank part, the cable part.

    python -I test_kit3d_look.py [--skills <folder holding course-visuals and course-module-ui>]

Serves plugin/skills (or the folder given: an older copy of the kit, to prove a check fails on it) on a free port and drives
headless Chrome with shot3d.mjs. Needs Node and Chrome; about a minute.
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
SKILLS = os.path.dirname(os.path.dirname(KIT))
if "--skills" in sys.argv:
    SKILLS = sys.argv[sys.argv.index("--skills") + 1]
SHOT = os.path.join(HERE, "shot3d.mjs")
FAILS = []
TMP = tempfile.mkdtemp(prefix="test_kit3d_look_")


def check(what, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok else "  -> %s" % (detail,)))
    if not ok:
        FAILS.append(what)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        p = urllib.parse.unquote(urllib.parse.urlsplit(path).path)
        if p.startswith("/_tmp/"):
            return os.path.join(TMP, p[len("/_tmp/"):])
        return super().translate_path(path)

    def log_message(self, *a):
        pass


class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass


srv = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=SKILLS))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d/" % srv.server_address[1]
STUDIO = BASE + "course-visuals/kit3d/studio3d.html?spec=examples/%s.kit3d.json&w=%d&h=%d"
TSTUDIO = BASE + "course-visuals/kit3d/studio3d.html?spec=/_tmp/%s.kit3d.json&w=%d&h=%d"
J = "JSON.stringify(%s)"


def run(plan, *args):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(plan, f)
    try:
        p = subprocess.run(["node", SHOT, f.name] + list(args), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=3000)
    finally:
        os.remove(f.name)
    out = []
    for line in p.stdout.splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r.get("probe"), str):
            try:
                r["probe"] = json.loads(r["probe"])
            except ValueError:
                pass
        out.append(r)
    if len(out) < len(plan):
        out += [{"error": "no answer: " + (p.stderr or p.stdout)[-300:]}] * (len(plan) - len(out))
    return out


def write(name, spec):
    with open(os.path.join(TMP, name + ".kit3d.json"), "w", encoding="utf-8") as f:
        json.dump(spec, f)


def example(name):
    with open(os.path.join(SKILLS, "course-visuals", "kit3d", "examples", name + ".kit3d.json"), encoding="utf-8") as f:
        return json.load(f)


def spec_with(base, **kw):
    s = json.loads(json.dumps(base))
    s.update(kw)
    return s


PLANS = {}


def plan(name, shots, *args):
    if "--all" in sys.argv and not name.startswith("listfit"):
        return                                           # the full run measures the lists only
    PLANS[name] = (shots, args)


# ---------------------------------------------------------------- a list whose rows change from step to step
_g = example("m02_tank")
_names = [l for l in _g["labels"] if l.get("part") and not l.get("tag") and l.get("n") is None and not l.get("when")][:4]
for _l, _s in zip(_names, ([0, 3], [1], [1, 3], [0, 1, 3])):
    _l["steps"] = _s
write("grow", spec_with(_g, labels=_names, label_style="pins", steps=[{}, {}, {}, {}]))
GROW = J % r"""(function () {
  var S = k3.scene, bad = [], rows = [];
  function look(tag) {
    k3.render();                                          /* one frame: what is on screen right after the step */
    var b = S.list.getBoundingClientRect(), rs = [].slice.call(S.list.querySelectorAll('.k3-row'));
    rows.push(rs.length);
    rs.forEach(function (e) { var r = e.getBoundingClientRect();
      if (r.left < b.left - 1 || r.right > b.right + 1 || r.top < b.top - 1 || r.bottom > b.bottom + 1) bad.push(tag + ': ' + e.textContent); });
  }
  [1, 2].forEach(function (pass) { [0, 1, 2, 3].forEach(function (n) { k3.step(n); look('visit ' + pass + ' step ' + n); }); k3.hide(); k3.show(); });
  k3.step(3); look('Back to the last step');
  return {rows: rows, bad: bad};
})()"""
GROW_SIZES = ((489, 800), (1100, 640))
plan("grow", [{"url": TSTUDIO % ("grow", _w, _h), "wait": "window.k3ready", "settle": 800, "probe": GROW} for _w, _h in GROW_SIZES],
     "--w=1280", "--h=900")

# ---------------------------------------------------------------- one pin at a time beside a numbered list: the pin carries its line's number
ONE = J % r"""(function () {
  var S = k3.scene, st = S.stage, sl = document.createElement('section'), out = [];
  sl.className = 'slide'; st.parentNode.insertBefore(sl, st); sl.appendChild(st);
  function list(tag) { var o = sl.querySelector('.L'); if (o) { o.remove(); } o = document.createElement(tag); o.className = 'L'; o.innerHTML = '<li data-i="1">a</li><li data-i="2">b</li><li data-i="3">c</li>'; sl.appendChild(o); }
  function look() { return [0, 1, 2].map(function (n) { k3.step(n); k3.render(); var p = S.wrap.querySelector('.k3-lab:not(.k3-off) .k3-pin'), r = S.list.querySelector('.k3-rn'); return (p ? p.textContent : '-') + (r ? r.textContent : '-'); }); }
  list('ol'); out.push(look()); list('ul'); out.push(look());
  return out;
})()"""
_three = [dict(l) for l in _names]
for _i, _l in enumerate(_three):
    _l["steps"] = [_i]
write("one", spec_with(_g, labels=_three, label_style="pins", steps=[{"line": 1}, {"line": 2}, {"line": 3}, {}]))
plan("one", [{"url": TSTUDIO % ("one", 1100, 640), "wait": "window.k3ready", "settle": 800, "probe": ONE}], "--w=1280", "--h=900")

# ---------------------------------------------------------------- the slide's numbered lines already say every name: no second list
SAID = J % r"""(function () {
  var S = k3.scene, st = S.stage, sl = document.createElement('section');
  sl.className = 'slide'; st.parentNode.insertBefore(sl, st); sl.appendChild(st);
  function look(tag, lines) {
    var o = sl.querySelector('.L'); if (o) { o.remove(); }
    o = document.createElement(tag); o.className = 'L'; sl.appendChild(o);
    o.innerHTML = lines.map(function (t, i) { return '<li data-i="' + (i + 1) + '">' + t + '</li>'; }).join('');
    S.labels.forEach(function (l) { l.ownN = 0; }); S.pinNumbers(); S.listLayKey = ''; k3.render();
    return { rows: S.list.offsetHeight > 0, pins: [].map.call(S.wrap.querySelectorAll('.k3-lab:not(.k3-off) .k3-pin'), function (p) { return p.textContent; }).join('') };
  }
  var all = ['Exposed boundaries facing the cargo area', 'Tank domes', 'Cargo connections and control valves', 'Lifeboats - facing the cargo area'], out = {};
  out.said = look('ol', all);
  S.wrap.parentNode.classList.add('gb-fs3d-on'); k3.render(); out.full = S.list.offsetHeight > 0; S.wrap.parentNode.classList.remove('gb-fs3d-on');
  out.plain = look('ul', all);
  out.missing = look('ol', all.slice(0, 3).concat('Escape routes'));
  out.asked = look('ol', all.slice(0, 3).concat('<span class="asks">Which boats?</span> Lifeboats facing the cargo area'));
  return out;
})()"""
_four = [dict(l) for l in _names]
for _l, _t in zip(_four, ("Tank dome", "Cargo connections and control valves", "Boundary facing the cargo area", "Lifeboat facing the cargo area")):
    _l.pop("steps", None)
    _l["text"] = _t
write("said", spec_with(_g, labels=_four, label_style="pins", steps=[{}]))
plan("said", [{"url": TSTUDIO % ("said", 1100, 640), "wait": "window.k3ready", "settle": 800, "probe": SAID}], "--w=1280", "--h=900")

# ---------------------------------------------------------------- a table whose rows each go to a step: every row a target of 44 px
with open(os.path.join(TMP, "rows.html"), "w", encoding="utf-8") as _f:
    _f.write('<!DOCTYPE html><html><head><meta charset="utf-8">%s</head><body><main id="stage"><section class="slide L-table tight side active">'
             '<div class="words"><table class="tbl">%s</table></div></section></main></body></html>'
             % ("".join('<link rel="stylesheet" href="%scourse-module-ui/templates/%s.css">' % (BASE, c) for c in ("tokens", "deck")),
                "".join('<tr class="kit-tap" data-i="%d"><td>Row %d</td><td>One line</td></tr>' % (i, i) for i in range(1, 8))))
plan("rows", [{"url": BASE + "_tmp/rows.html", "wait": "document.readyState === 'complete'", "settle": 300,
               "probe": J % "[].map.call(document.querySelectorAll('tr'),function(r){return r.getBoundingClientRect().height;})"}],
     "--w=1024", "--h=768")

# ---------------------------------------------------------------- step 1: pins, the list, dark words
LABELS = r"""(function () {
  var S = k3.scene, wr = S.wrap.getBoundingClientRect(), cv = S.wrap.querySelector('canvas').getBoundingClientRect(), o = {};
  function rc(e) { var r = e.getBoundingClientRect(); return [r.left - wr.left, r.top - wr.top, r.width, r.height]; }
  var pins = [].slice.call(S.wrap.querySelectorAll('.k3-lab:not(.k3-off) .k3-pin'));
  var rows = [].slice.call(S.wrap.querySelectorAll('.k3-list .k3-row'));
  var list = S.wrap.querySelector('.k3-list');
  o.pins = pins.length; o.pinText = pins.map(function (e) { return e.textContent; });
  o.rows = rows.length; o.rowText = rows.map(function (e) { return e.textContent; });
  o.rowH = rows.map(function (e) { return Math.round(e.getBoundingClientRect().height); });
  o.rowPick = rows.every(function (e) { return !!e.getAttribute('data-3d-part'); });
  o.listR = list && list.offsetWidth ? rc(list) : null;
  o.canvas = [Math.round(cv.left - wr.left), Math.round(cv.top - wr.top), Math.round(cv.width), Math.round(cv.height)];
  o.wrap = [Math.round(wr.width), Math.round(wr.height)];
  o.size = k3.info().size;
  var bad = [];
  pins.forEach(function (a, i) { var ra = a.getBoundingClientRect();
    if (ra.left < wr.left - 1 || ra.right > cv.right + 1 || ra.top < wr.top - 1 || ra.bottom > cv.bottom + 1) bad.push('edge ' + a.textContent);
    pins.slice(i + 1).forEach(function (b) { var rb = b.getBoundingClientRect(), dx = (ra.left + ra.right - rb.left - rb.right) / 2, dy = (ra.top + ra.bottom - rb.top - rb.bottom) / 2;
      if (Math.sqrt(dx * dx + dy * dy) < 30) bad.push(a.textContent + '/' + b.textContent); }); });
  o.bad = bad;
  o.tapPin = pins.length ? (function () { var cs = getComputedStyle(pins[0], '::before'); return [parseFloat(cs.width), parseFloat(cs.height)]; })() : null;
  o.pinSize = pins.length ? [pins[0].offsetWidth, pins[0].offsetHeight] : null;
  var plain = S.wrap.querySelector('.k3-lab:not(.k3-off) .k3-plain');
  o.plain = !!plain;
  if (plain) { var cs = getComputedStyle(plain), st = plain.parentNode.querySelector('.k3-stem');
    o.plainBg = cs.backgroundColor; o.plainBorder = cs.borderTopWidth; o.plainColor = cs.color; o.stemW = st ? st.offsetWidth : null; }
  var tag = S.wrap.querySelector('.k3-tag'); o.tag = tag ? getComputedStyle(tag).backgroundColor : null;
  var plates = [].slice.call(S.wrap.querySelectorAll('.k3-lab:not(.k3-off) .k3-pill:not(.k3-tag):not(.k3-pin):not(.k3-plain)'));
  o.plates = plates.length;
  return o;
})()"""
CLICK_ROW = ("(function(){var r=document.querySelector('.k3-list .k3-row[data-3d-part]'),k=r.getAttribute('data-3d-part');r.click();"
             "return k;})()")
AFTER_ROW = J % ("(function(){var S=k3.scene,rs=[].slice.call(document.querySelectorAll('.k3-list .k3-row')),"
                 "p=document.querySelector('.k3-pin.k3-hl');return {sel:k3.current(),rowHl:rs.filter(function(r){return r.className.indexOf('k3-hl')>=0;}).length,"
                 "pressed:rs.filter(function(r){return r.getAttribute('aria-pressed')==='true';}).length,pinHl:!!p};})()")
CLICK_LABELS = "[].slice.call(document.querySelectorAll('.k3-btn')).filter(function(x){return x.textContent==='Labels';})[0].click()"
HIDE = J % ("(function(){var S=k3.scene,rs=[].slice.call(S.wrap.querySelectorAll('.k3-list .k3-row')).length;"
            "return {pins:S.wrap.querySelectorAll('.k3-lab:not(.k3-off)').length,rows:rs};})()")

write("words", spec_with(example("m02_tank"), label_style="words"))
plan("labels", [
    {"url": STUDIO % ("m02_tank", 1100, 640), "wait": "window.k3ready", "settle": 1200, "probe": J % LABELS},
    {"do": CLICK_ROW, "settle": 1200, "probe": AFTER_ROW},
    {"do": "k3.select(null)", "settle": 900, "probe": J % LABELS},
    {"do": CLICK_LABELS, "settle": 900, "probe": HIDE},
    {"url": STUDIO % ("m02_tank", 640, 520), "wait": "window.k3ready", "settle": 1200, "probe": J % LABELS},
    {"url": STUDIO % ("kit_tank_c_layers", 900, 560), "wait": "window.k3ready", "settle": 1200, "probe": J % LABELS},
    {"url": TSTUDIO % ("words", 1100, 640), "wait": "window.k3ready", "settle": 1200, "probe": J % LABELS},
], "--w=1100", "--h=700")

# ---------------------------------------------------------------- step 2: quiet controls
CTL = J % ("(function(){function lum(c){var a=c.match(/[\\d.]+/g).slice(0,3).map(function(v){v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)});"
           "return .2126*a[0]+.7152*a[1]+.0722*a[2]}"
           "var out={btns:[]};[].forEach.call(document.querySelectorAll('.k3-btn,.k3-fs,.gb-fs3d-btn'),function(b){var cs=getComputedStyle(b),r=b.getBoundingClientRect();"
           "out.btns.push({t:b.textContent||'icon',pressed:b.getAttribute('aria-pressed'),bgL:lum(cs.backgroundColor),fgL:lum(cs.color),bg:cs.backgroundColor,h:Math.round(r.height),w:Math.round(r.width),"
           "in:!!b.closest('.k3-ctl')&&!b.hasAttribute('data-overlay'),x:r.left,x2:r.right,foot:r.bottom,top:(b.closest('.kit3d-stage')||document).querySelector('.k3').getBoundingClientRect().top});});return out;})()")
DECK_FS = BASE + "course-visuals/kit3d/scripts/fixtures/deck_kit3d.html"
plan("ctl", [
    {"url": STUDIO % ("kit_screw_compressor", 1000, 640), "wait": "window.k3ready", "settle": 800, "probe": CTL},
    {"url": DECK_FS, "wait": "document.getElementById('startBtn')", "do": ["document.getElementById('startBtn').click()", "document.getElementById('btnNext').click()"], "settle": 3500, "probe": CTL},
], "--w=1280", "--h=720")

# ---------------------------------------------------------------- step 3: ground and light
LIGHT = J % ("(function(){var S=k3.scene,ga=S.groundArt,n=0,dark=0;S.root.traverse(function(o){if(o.isLineSegments&&o.material.color&&o.material.color.r<0.05&&o.userData.noPick){n+=o.geometry.attributes.position.count/2;}});"
             "return {art:!!ga&&ga.visible,artMap:!!(ga&&ga.material.map),artDepth:ga?ga.material.depthWrite:null,sunX:S.sun.position.x-S.box.getCenter(new THREE.Vector3()).x,"
             "shadow:S.groundMesh?S.groundMesh.material.opacity:null,env:!!S.scene.environment,sunI:S.sun.intensity,edges:n,warn:k3.info().warnings};})()")
plan("light", [
    {"url": STUDIO % ("kit_tank_c_layers", 900, 560), "wait": "window.k3ready", "settle": 800, "probe": LIGHT},
    {"url": STUDIO % ("m03_station", 900, 560), "wait": "window.k3ready", "settle": 800, "probe": LIGHT},
], "--w=900", "--h=640")

# ---------------------------------------------------------------- steps 4 and 5: the detailed tank part and the cable part
PART_PROBE = J % ("(function(){var i=k3.info(),S=k3.scene,e=0;S.root.traverse(function(o){if(o.isLineSegments&&o.userData.noPick)e+=o.geometry.attributes.position.count/2;});"
                  "return {ok:i.ok,warn:i.warnings,parts:i.parts,tri:i.triangles,calls:i.calls,states:i.states,edges:e,labels:i.labels.map(function(l){return l.text}),"
                  "pl:(function(){var p=S.placement();return {faults:p.labels.length,checked:p.checked.length,unsup:p.unsupported.length};})()}})()")
STATES = "k3.step(1)"
plan("parts", [
    {"url": STUDIO % ("kit_tank_c_hold", 1100, 640), "wait": "window.k3ready", "settle": 1500, "probe": PART_PROBE},
    {"do": "k3.step(2)", "settle": 1500, "probe": J % "(function(){return {s:k3.info().states}})()"},
    {"do": "k3.step(3)", "settle": 1500, "probe": J % "(function(){return {s:k3.info().states}})()"},
    {"url": STUDIO % ("kit_power_cable", 1100, 640), "wait": "window.k3ready", "settle": 1200, "probe": PART_PROBE},
], "--w=1100", "--h=700")

# ---------------------------------------------------------------- round two: the ground reaches the panel colour, the size, the font
write("ground2", {"label": "test: a crate with a long thin rail beside it", "units": "m", "view": {"az": 30, "el": 24},
                  "parts": [{"id": "crate", "type": "box", "at": [0, 0.5, 0], "size": [2, 1, 2], "mat": "steel"},
                            {"id": "rail", "type": "box", "at": [0, 3, 3], "size": [12, 0.03, 0.03], "mat": "steel"}],
                  "labels": [{"part": "crate", "text": "Crate"}]})
GROUND2 = J % ("(function(){var S=k3.scene,cs=getComputedStyle(S.wrap.querySelector('canvas')),r=null,c=null;"
               "S.root.traverse(function(m){if(m.isMesh&&m.userData.part==='rail')r=m.castShadow;if(m.isMesh&&m.userData.part==='crate')c=m.castShadow;});"
               "var mi=cs.webkitMaskImage||cs.maskImage||'';"
               "return {mask:(mi.match(/linear-gradient/g)||[]).length,rail:r,crate:c,fade:!!(S.groundMesh&&S.groundMesh.material.onBeforeCompile&&String(S.groundMesh.material.onBeforeCompile).indexOf('smoothstep')>=0)};})()")
# what is really drawn: the ground left out, the pixels the model covers (alpha), against the picture beside the list
FILL = J % ("(function(){var S=k3.scene,gl=S.r.getContext(),a=S.groundArt,b=S.groundMesh,va=a&&a.visible,vb=b&&b.visible;if(a)a.visible=false;if(b)b.visible=false;"
            "S.r.render(S.scene,S.camera);var W=gl.drawingBufferWidth,H=gl.drawingBufferHeight,px=new Uint8Array(W*H*4);gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,px);"
            "var x0=W,x1=-1,y0=H,y1=-1,x,y;for(y=0;y<H;y++)for(x=0;x<W;x++){if(px[(y*W+x)*4+3]>24){if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y;}}"
            "if(a)a.visible=va;if(b)b.visible=vb;var w=(x1-x0+1)/W,h=(y1-y0+1)/H;return {w:w,h:h,m:Math.max(w,h),size:k3.info().size};})()")
FONTS = J % ("(function(){var r=document.querySelector('.k3-row'),b=document.querySelector('.k3-btn'),ok=false;"
             "ok=window.__inter==='loaded';"
             "return {row:r?getComputedStyle(r).fontFamily:'',btn:b?getComputedStyle(b).fontFamily:'',loaded:ok};})()")
LOADF = "document.fonts.load('600 18px Inter').then(function(f){window.__inter=f.length&&f[0].status})"
write("ownnum", {"label": "Four boxes", "units": "m", "parts": [{"id": "p%d" % i, "type": "box", "at": [i * 2, 0.5, 0], "size": [1, 1, 1]} for i in range(4)],
                 "labels": [{"part": "p0", "text": "2 Tank"}, {"part": "p1", "text": "1 Bow"}, {"part": "p2", "text": "4 Mast"}, {"part": "p3", "text": "3 House"}]})
plan("round2", [
    {"url": TSTUDIO % ("ground2", 900, 560), "wait": "window.k3ready", "settle": 800, "probe": GROUND2},
    {"url": STUDIO % ("kit_hydrant_station", 1280, 720), "wait": "window.k3ready", "settle": 1200, "probe": FILL},
    {"url": STUDIO % ("kit_screw_compressor", 1280, 720), "wait": "window.k3ready", "settle": 1200, "probe": FILL},
    {"url": STUDIO % ("m01_hull", 1280, 720), "wait": "window.k3ready", "settle": 1200, "probe": FILL},
    {"url": STUDIO % ("m02_tank", 1280, 720), "wait": "window.k3ready", "settle": 1200, "probe": FILL},
    {"url": STUDIO % ("kit_screw_compressor", 1280, 720), "wait": "window.k3ready", "do": LOADF, "settle": 1800, "probe": FONTS},
    {"url": DECK_FS, "wait": "document.getElementById('startBtn')", "do": ["document.getElementById('startBtn').click()", "document.getElementById('btnNext').click()"], "settle": 3500, "probe": FONTS},
    {"url": STUDIO % ("kit_screw_compressor", 800, 480), "wait": "window.k3ready", "settle": 1200,
     "probe": J % ("(function(){var p=document.querySelector('.k3-pin'),c=getComputedStyle(p);return {w:p.offsetWidth,h:p.offsetHeight,r:c.borderTopLeftRadius,small:!!document.querySelector('.k3-small')};})()")},
    {"url": BASE + "course-visuals/kit3d/scripts/fixtures/deck_kit3d_pins.html", "wait": "document.getElementById('startBtn')",
     "do": ["document.getElementById('startBtn').click();setTimeout(function(){document.getElementById('btnNext').click();},2500)"], "settle": 6500,
     "probe": J % ("(function(){var ch=document.getElementById('chrome').getBoundingClientRect(),rs=[].slice.call(document.querySelectorAll('#s1 .k3-row')),hit=[];"
                   "rs.forEach(function(r){var q=r.getBoundingClientRect();if(q.left<ch.right&&q.right>ch.left&&q.top<ch.bottom&&q.bottom>ch.top)hit.push(r.textContent);});"
                   "var bs=[].slice.call(document.querySelectorAll('#s1 .k3-btn')).filter(function(b){var q=b.getBoundingClientRect();return q.left<ch.right&&q.right>ch.left&&q.top<ch.bottom&&q.bottom>ch.top;}).length;"
                   "function lum(c){var m=c.match(/[\\d.]+/g).slice(0,3).map(function(v){v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);});return 0.2126*m[0]+0.7152*m[1]+0.0722*m[2];}"
                   "function con(e){var a=lum(getComputedStyle(e).color),b=lum(getComputedStyle(document.querySelector('#s1 .pic')).backgroundColor);return (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);}"
                   "var l=document.querySelector('#s1 .k3-list').getBoundingClientRect(),cut=[],broken=[],low=99;"
                   "rs.forEach(function(r){var t=r.querySelector('.k3-rt'),q=t.getBoundingClientRect(),n=t.firstChild,i=0;low=Math.min(low,con(t),con(r.querySelector('.k3-rn')));"
                   "if(q.bottom>l.bottom+1||q.right>l.right+1)cut.push(t.textContent);"
                   "t.textContent.split(' ').forEach(function(w){var g=document.createRange();g.setStart(n,i);g.setEnd(n,i+w.length);if(g.getClientRects().length>1)broken.push(w);i+=w.length+1;});});"
                   "return {rows:rs.length,hit:hit,btnUnder:bs,low:low,cut:cut,broken:broken,chrome:Math.round(ch.width)};})()")},
    {"do": ["(function go(n){if(n&&document.querySelector('.slide.active').id!=='s2'){document.getElementById('btnNext').click();setTimeout(function(){go(n-1);},300);}})(9)"], "settle": 4000,
     "probe": J % ("(function(){var s=document.querySelector('.slide.active'),l=s.querySelector('.k3-list').getBoundingClientRect(),rs=[].slice.call(s.querySelectorAll('.k3-row'));"
                   "return {id:s.id,rows:rs.length,h:l.height,cut:rs.filter(function(r){return r.getBoundingClientRect().bottom>l.bottom+1;}).length};})()")},
    {"do": ["(function go(n){if(n&&document.querySelector('.slide.active').id!=='s3'){document.getElementById('btnNext').click();setTimeout(function(){go(n-1);},300);}})(9)"], "settle": 5000,
     "probe": J % ("(function(){var s=document.querySelector('.slide.active'),l=s.querySelector('.k3-list').getBoundingClientRect(),c=[document.getElementById('chrome'),s.querySelector('.cap')].map(function(e){return e.getBoundingClientRect();}),rs=[].slice.call(s.querySelectorAll('.k3-row'));"
                   "return {id:s.id,rows:rs.length,cut:rs.filter(function(r){return r.getBoundingClientRect().bottom>l.bottom+1;}).length,"
                   "over:rs.filter(function(r){var q=r.getBoundingClientRect();return c.some(function(b){return q.left<b.right&&q.right>b.left&&q.top<b.bottom&&q.bottom>b.top;});}).length};})()")},
    {"url": TSTUDIO % ("ownnum", 1100, 640), "wait": "window.k3ready", "settle": 1000,
     "probe": J % ("(function(){return {pins:k3.scene.labels.map(function(l){return l.num.textContent+' '+l.text;}),"
                   "rows:[].map.call(document.querySelectorAll('.k3-row'),function(r){return r.querySelector('.k3-rn').textContent+'|'+r.querySelector('.k3-rt').textContent;})};})()")},
], "--w=1280", "--h=800")

# ---------------------------------------------------------------- every name of the list whole, inside its row, its box and the panel
LISTFIT = J % ("(function(){var S=k3.scene,w=S.wrap.getBoundingClientRect(),l=S.list,bad=[],rs=[].slice.call(S.wrap.querySelectorAll('.k3-row'));"
               "if(!S.pinN)return {none:true};var lr=l.getBoundingClientRect(),exp=S.labels.filter(function(x){return x.pin&&S.labelShown(x);}).length;"
               "rs.forEach(function(r){var q=r.getBoundingClientRect(),t=r.querySelector('.k3-rt'),g=document.createRange();g.selectNodeContents(t);var b=g.getBoundingClientRect();"
               "if(b.height<1||b.bottom>q.bottom+1||b.top<q.top-1||b.right>q.right+1||b.left<q.left-1||q.bottom>lr.bottom+1||q.right>lr.right+1||q.bottom>w.bottom+1||q.right>w.right+1||q.top<w.top-1)bad.push(r.textContent);});"
               "return {rows:rs.length,exp:exp,bad:bad,mode:S.wrap.className,fs:parseFloat(getComputedStyle(rs[0]).fontSize)};})()")
LIST_SIZES = ((690, 418), (800, 480), (1100, 640), (560, 720))
LIST_NAMES = ["kit_airlock", "kit_dcp_installation", "kit_cargo_manifold_short", "kit_cargo_control_room", "kit_tank_c_hold", "m01_hull"]
if "--all" in sys.argv:
    LIST_NAMES = sorted(f[:-len(".kit3d.json")] for f in os.listdir(os.path.join(SKILLS, "course-visuals", "kit3d", "examples"))
                        if f.endswith(".kit3d.json") and not f.startswith("catalogue"))
for _a in sys.argv:
    if _a.startswith("--names="):
        LIST_NAMES = _a[8:].split(",")
for _w, _h in LIST_SIZES:
    plan("listfit%dx%d" % (_w, _h), [{"url": STUDIO % (n, _w, _h), "wait": "window.k3ready", "settle": 1000, "probe": LISTFIT} for n in LIST_NAMES],
         "--w=%d" % (_w + 20), "--h=%d" % (_h + 20))

try:
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(PLANS)) as ex:
        futures = {name: ex.submit(run, shots, *args) for name, (shots, args) in PLANS.items()}
        R = {name: fu.result() for name, fu in futures.items()}
finally:
    pass

if "--all" in sys.argv:                                    # the full run: the lists of every example at the four sizes, nothing else
    for _w, _h in LIST_SIZES:
        probs = []
        for n, x in zip(LIST_NAMES, R["listfit%dx%d" % (_w, _h)]):
            p = x.get("probe") or {}
            if p.get("none"):
                continue
            if not p or p.get("rows") != p.get("exp") or p.get("bad") or (p.get("fs") or 0) < 14:
                probs.append((n, p if p else x.get("error")))
        check("lists: at %dx%d every name is whole, inside its row and the panel, no row missing (%d examples)" % (_w, _h, len(LIST_NAMES)), not probs, probs[:6])
    srv.shutdown()
    shutil.rmtree(TMP, ignore_errors=True)
    print("ALL PASS" if not FAILS else "%d FAILED" % len(FAILS))
    sys.exit(1 if FAILS else 0)

r = R["labels"]
a, b, c, hid, n, plain, words = [(x.get("probe") or {}) for x in r]
check("step 1: a scene with 4+ names shows numbered pins on the parts, no name plates",
      a.get("pins", 0) >= 4 and a.get("plates") == 0 and all(t.strip().isdigit() for t in a.get("pinText") or ["x"]), a)
check("step 1: the names are a plain list beside the model: one row each, number then name, picked rows",
      a.get("rows", 0) >= 4 and a.get("rowPick") and (a.get("rowText") or [""])[0].replace(" ", "").startswith("1"), a)
check("step 1: every row of the list is a target of 44 px or more", a.get("rowH") and min(a.get("rowH")) >= 44, a.get("rowH"))
check("step 1: a pin is a 32 px disc with a 44 px tap area", a.get("pinSize") == [32, 32] and a.get("tapPin") and min(a["tapPin"]) >= 44, (a.get("pinSize"), a.get("tapPin")))
lr = a.get("listR") or [0, 0, 0, 0]
check("step 1: the list stands beside the picture (right of it), the picture is narrowed to make room, never covered",
      lr[2] > 150 and a.get("canvas", [0, 0, 0])[2] + lr[2] <= (a.get("wrap") or [0])[0] + 1 and (a.get("size") or [0])[0] <= a["canvas"][2] + 1, a)
check("step 1: pins do not touch each other and stay in the picture", a.get("bad") == [], a.get("bad"))
check("step 1: a row selects its part, marks the row and the pin", b.get("sel") and b.get("rowHl") == 1 and b.get("pressed") == 1 and b.get("pinHl"), b)
check("step 1: the Labels button hides the pins and the list", hid.get("pins") == 0 and hid.get("rows") == 0, hid)
check("step 1: a measured value (B = 30 m) keeps its own look (amber tag)", bool(a.get("tag")) and "233" in (a.get("tag") or ""), a.get("tag"))
nl = n.get("listR") or [0, 0, 0, 0]
check("step 1: in a narrow box the list stands under the picture, not over it",
      n.get("rows", 0) >= 4 and nl[1] >= (n.get("canvas") or [0, 0, 0, 0])[3] - 2 and nl[2] >= 400, n)
check("step 1: with 1-3 names they stay at the part as dark words on a thin leader: no plate, no fill, no border",
      plain.get("plain") and plain.get("pins") == 0 and plain.get("rows") == 0 and plain.get("plainBg") in ("rgba(0, 0, 0, 0)", "transparent")
      and plain.get("plainBorder") == "0px" and (plain.get("stemW") or 9) <= 1, plain)
check("step 1: \"label_style\": \"words\" brings the old plates back", words.get("pins") == 0 and words.get("plates", 0) >= 4, words)

for what, x in zip(("the studio page", "a deck"), R["ctl"]):
    bt = (x.get("probe") or {}).get("btns") or []
    off = [b for b in bt if b["pressed"] != "true"]
    check("step 2: in %s the buttons are one strip above the picture, one after the other, 47 px or more to touch, none over the model" % what,
          len(bt) >= 2 and all(b["h"] >= 47 and b["w"] >= 48 and b["in"] and b["foot"] <= b["top"] + 1 for b in bt) and
          not any(p["x"] < q["x2"] - 1 and q["x"] < p["x2"] - 1 for i, p in enumerate(bt) for q in bt[i + 1:]), bt)
    check("step 2: in %s a button that is on is filled whole, the others show the ground" % what,
          any(b["t"] == "Labels" and b["pressed"] == "true" and "0, 0, 0, 0" not in b["bg"] and abs(b["bgL"] - b["fgL"]) > 0.6 for b in bt)
          and off and all("0, 0, 0, 0" in b["bg"] for b in off), bt)

a, b = [(x.get("probe") or {}) for x in R["light"]]
check("step 3: the model stands on a soft ground picture drawn once (a texture, no depth write), and its flat shadow is faint",
      a.get("art") and a.get("artMap") and a.get("artDepth") is False and (a.get("shadow") or 1) <= 0.25, a)
check("step 3: the light comes from one side (the left), strong against a dim room", (a.get("sunX") or 0) < 0 and (a.get("sunI") or 0) >= 2, a)
check("step 3: cut faces have thin dark edges", (a.get("edges") or 0) >= 40, a)
check("step 3: a scene with a floor of its own gets no second ground", not b.get("art"), b)

t, t2, t3, cb = [(x.get("probe") or {}) for x in R["parts"]]
SUBS = ("shell", "insulation", "cladding", "hull", "saddles", "dome", "sump", "pump", "gauge", "spray", "relief", "mast", "lines", "bulkhead", "seams", "vapour", "valves", "liquid")
check("step 4: the hold part builds with no warning, every piece is a part that can be picked", t.get("ok") and not t.get("warn")
      and all("tc_" + s in (t.get("parts") or []) for s in SUBS), (t.get("warn"), t.get("parts")))
check("step 4: the part stays inside the tablet budget (< 120,000 triangles, < 80 draw calls)", 0 < (t.get("tri") or 0) < 120000 and 0 < (t.get("calls") or 0) < 80, (t.get("tri"), t.get("calls")))
check("step 4: the labels are plain part names - no sentence, no full stop", len(t.get("labels") or []) >= 10 and all(len(x.split()) <= 3 and "." not in x for x in t["labels"]), t.get("labels"))
check("step 4: every label stands on its own part (no fault in placement)", (t.get("pl") or {}).get("faults", 9) == 0 and (t.get("pl") or {}).get("checked", 0) >= 8, t.get("pl"))
check("step 4: the modes are steps: cool-down, discharge (level falls) and relief set their states",
      (t2.get("s") or {}).get("tc.discharge") == 1 and (t2.get("s") or {}).get("tc.level", 1) < 0.3 and (t3.get("s") or {}).get("tc.relief") == 1, (t2, t3))
check("step 5: the cable builds with its four layers as parts, thin dark edges on the cut faces, a few thousand triangles",
      cb.get("ok") and not cb.get("warn") and all("cable_" + s in (cb.get("parts") or []) for s in ("core", "insulation", "screen", "sheath"))
      and (cb.get("edges") or 0) >= 40 and 5000 < (cb.get("tri") or 0) < 20000 and (cb.get("pl") or {}).get("faults", 9) == 0, cb)

g2, f1, f2, f3, f4, fo1, fo2, sp, dp, dl, dc, nn = [(x.get("probe") or {}) for x in R["round2"]]
check("round 2: a pin in a small box is still a 32 px round disc", sp.get("w") == 32 and sp.get("h") == 32 and sp.get("small") and sp.get("r") in ("50%", "16px"), sp)
check("round 2: in a deck whose picture runs to the Back / Next corner, the list and the buttons are not under them",
      dp.get("rows", 0) >= 4 and dp.get("hit") == [] and dp.get("btnUnder") == 0, dp)
check("in a deck's Navy panel beside a full row of controls every name is whole, no word is broken, and it reads at 4.5 : 1 or more",
      dp.get("chrome", 0) > 400 and dp.get("low", 0) >= 4.5 and dp.get("cut") == [] and dp.get("broken") == [], dp)
check("a scene the deck built while its slide was hidden shows its whole list", dl.get("id") == "s2" and dl.get("rows", 0) >= 4 and dl.get("cut") == 0, dl)
check("on an opening slide the list stands clear of the title card and the controls", dc.get("id") == "s3" and dc.get("rows", 0) >= 4 and dc.get("cut") == 0 and dc.get("over") == 0, dc)
check("names with a number of their own keep it on the pin and once in the list, in order",
      nn.get("rows") == ["1|Bow", "2|Tank", "3|House", "4|Mast"] and all(p.split()[0] == p.split()[1] for p in nn.get("pins") or ["x y"]), nn)
check("round 2: the canvas fades into the panel at every edge (a mask on all four sides), so the ground has no hard line where it ends",
      g2.get("mask") == 2, g2)
check("round 2: the cast shadow fades with distance and a thin rail casts none, a crate does", g2.get("fade") and g2.get("rail") is False and g2.get("crate") is True, g2)
for what, f in (("the hydrant", f1), ("the compressor", f2), ("the hull", f3), ("the tank", f4)):
    check("round 2: %s fills at least 80%% of the picture's width or height beside the list" % what, f.get("m", 0) >= 0.8, f)
for what, f in (("the studio page", fo1), ("a deck", fo2)):
    check("round 2: in %s the list and the buttons are set in Inter, and Inter is loaded" % what,
          (f.get("loaded") or what == "a deck") and "Inter" in (f.get("row") or "") and "Inter" in (f.get("btn") or ""), f)

_o = (R.get("one") or [{}])[0]
check("a pin alone carries the number of its line in a numbered list, and 1 beside an unnumbered one", _o.get("probe") == [["11", "22", "33"], ["11", "11", "11"]], _o)
_s = ((R.get("said") or [{}])[0].get("probe")) or {}
check("names the slide's numbered lines already say: no second list, and the pins carry those lines' numbers", _s.get("said") == {"rows": False, "pins": "2314"}, _s)
check("in full screen, where the slide's lines are not seen, the list is back", _s.get("full") is True, _s)
check("an unnumbered list, a name no line says or a line still asked keeps the picture's own list",
      [(_s.get(k) or {}).get("rows") for k in ("plain", "missing", "asked")] == [True] * 3 and (_s.get("missing") or {}).get("pins") == "1234", _s)
_r = (R.get("rows") or [{}])[0]
check("a table's tappable rows are 44 px or more at 1024x768", len(_r.get("probe") or []) == 7 and min(_r["probe"]) >= 44, _r)
for (_w, _h), x in zip(GROW_SIZES, R.get("grow") or []):
    p = x.get("probe") or {}
    check("lists: at %dx%d a list that grows from step to step is whole in the step's first frame, on every visit" % (_w, _h),
          p.get("rows") == [2, 3, 0, 3] * 2 + [3] and p.get("bad") == [], p or x.get("error"))

for _w, _h in LIST_SIZES:
    res = R["listfit%dx%d" % (_w, _h)]
    probs = []
    for n, x in zip(LIST_NAMES, res):
        p = x.get("probe") or {}
        if p.get("none"):
            continue
        if not p or p.get("rows") != p.get("exp") or p.get("bad") or (p.get("fs") or 0) < 14:
            probs.append((n, p if p else x.get("error")))
    check("lists: at %dx%d every name is whole, inside its row and the panel, no row missing (%d scenes)" % (_w, _h, len(LIST_NAMES)), not probs, probs[:4])

srv.shutdown()
shutil.rmtree(TMP, ignore_errors=True)
print()
print("ALL PASS" if not FAILS else "%d FAILED: %s" % (len(FAILS), "; ".join(FAILS)))
sys.exit(1 if FAILS else 0)
