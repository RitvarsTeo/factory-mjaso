# -*- coding: utf-8 -*-
"""test_pins_chrome - a pin never sits under the page buttons (IGF M09 s01c: a tall photograph with a pin near its foot).

    python test_pins_chrome.py

Draws a pins slide with deck_render.py - a tall portrait photograph on the right with its lowest pin near the bottom edge,
and a wide one - in the real tokens.css, deck.css and gb_deck.js, with the page buttons (#chrome) in headless Chrome or
Edge at 1024x768, 1280x720, 1280x800 and 1920x1080, and measures whether any pin's box meets the buttons' box. The crop
is sized to the pins' span; the foot of the picture column is kept clear for the buttons. Skips, and says so, when no Chrome
or Edge is installed.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
from html import unescape
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SKILLS / "course-factory" / "compile" / "scripts"))
from test_audit_drawing import browser, browser_slots  # noqa: E402
import deck_render as dr  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PASS, FAIL = [], []
UI = SKILLS / "course-module-ux" / ".." / "course-module-ui" / "templates"
ENGINE = SKILLS / "course-module-ux" / "assets" / "gb_deck.js"
SIZES = ((1024, 768), (1280, 720), (1280, 800), (1920, 1080))


def photo(w, h):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"><rect width="100%%" height="100%%" fill="#889"/></svg>' % (w, h))
    return '<img src="data:image/svg+xml,%s" alt="x">' % svg.replace("<", "%3C").replace(">", "%3E").replace('"', "'")


def slide(w, h, spots, side="right"):
    c = {"attrs": {"id": "s03", "data-title": "T", "data-cue": "Say: the cue.", "data-kind": "Theory"}, "kind": "slide",
         "label": "Theory", "place": "M09 - 3 / 20", "n": 3, "field": "text", "fig": photo(w, h), "is_photo": True,
         "aspect": w / float(h), "px_w": w, "layout": "pins", "side": side, "share": "most", "title": "Where the gas is read",
         "spots": spots, "lines": [(1, "The probe at the tank opening"), (2, "The display with its four channels"),
                                   (3, "The sampling hose")]}
    c["words"] = 18
    return c


CASES = {
    "tall portrait photo, lowest pin at 93 % of its height": slide(900, 1200, {1: [450, 150], 2: [300, 700], 3: [520, 1116]}),
    "wide photo, lowest pin at 90 %": slide(1600, 1000, {1: [300, 200], 2: [800, 500], 3: [1200, 900]}),
}


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("  ok    " if ok else "  FAIL  ") + name + (("  -> " + str(detail)[:600]) if detail and not ok else ""))


def page(c):
    html = dr.render(c)[0]
    css = "".join('<link rel="stylesheet" href="%s">' % (UI / f).as_uri() for f in ("tokens.css", "deck.css"))
    probe = """<script>
window.addEventListener("load", function () {
  var s = document.querySelector(".slide"); s.classList.add("active");
  setTimeout(function () {
    var ch = document.getElementById("chrome").getBoundingClientRect(), hit = [], n = 0;
    s.querySelectorAll(".pin").forEach(function (p) {
      var r = p.getBoundingClientRect(); n++;
      if (r.right > ch.left && r.left < ch.right && r.bottom > ch.top && r.top < ch.bottom) { hit.push(p.textContent); }
    });
    var pic = s.querySelector(".pic").getBoundingClientRect(), pins = [].map.call(s.querySelectorAll(".pin"), function (p) {
      var r = p.getBoundingClientRect(); return Math.round(r.top) + "-" + Math.round(r.bottom) + ":" + Math.round(r.left) + "-" + Math.round(r.right); });
    var off = [].filter.call(s.querySelectorAll(".pin"), function (p) {
      var r = p.getBoundingClientRect(); return r.top < pic.top || r.bottom > pic.bottom || r.left < pic.left || r.right > pic.right; }).length;
    document.getElementById("out").textContent = JSON.stringify({pins: n, under: hit, off: off, vw: innerWidth, vh: innerHeight,
      chrome: [Math.round(ch.left), Math.round(ch.top), Math.round(ch.right), Math.round(ch.bottom)], where: pins});
  }, 900);
});
</script>"""
    chrome = ('<div id="chrome"><button class="cbtn" id="btnPrev"></button><div id="counter"><b>3</b> / 9</div>'
              '<button class="cbtn" id="btnNext"></button></div>')
    return ('<!DOCTYPE html><html><head><meta charset="utf-8">%s</head><body><main id="stage">%s</main>%s<pre id="out"></pre>'
            '<script src="%s"></script>%s</body></html>' % (css, html, chrome, ENGINE.as_uri(), probe))


def measure(exe, prof, f, w, h):
    p = browser_slots.run([exe, "--headless=new", "--disable-gpu", "--user-data-dir=" + prof, "--allow-file-access-from-files",
                           "--window-size=%d,%d" % (w + 16, h + 95), "--virtual-time-budget=4000", "--dump-dom", f.as_uri()],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    m = re.search(r'<pre id="out">(.*?)</pre>', p.stdout, re.S)
    return json.loads(unescape(m.group(1))) if m and m.group(1).strip() else None


def main():
    exe = browser()
    if not exe:
        print("  skip  no Chrome or Edge found - the pins were not measured")
        return 0
    tmp = Path(tempfile.mkdtemp(prefix="pins_chrome_"))
    try:
        for i, (name, c) in enumerate(CASES.items()):
            f = tmp / ("pins%d.html" % i)
            f.write_text(page(c), encoding="utf-8")
            for w, h in SIZES:
                r = measure(exe, str(tmp / "prof"), f, w, h)
                ok = bool(r) and (r["vw"], r["vh"]) == (w, h) and r["pins"] == 3 and not r["under"] and r["off"] == 0
                check("%s: no pin under the page buttons, every pin on its picture, at %dx%d" % (name, w, h), ok, r)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
