# -*- coding: utf-8 -*-
"""test_claim_reveal_rows - a claim slide's answer reads as separate rows (IGF Basic M05 s09, M09 s01e, M10 s01f, M13 s01b:
"reveal rows mislabelled / run-together lines, stem printed twice, big empty gap, False already shows as chosen").

    python test_claim_reveal_rows.py [templates folder holding tokens.css and deck.css]

Draws a claim slide (the claim, its question, the vote, the answer with labelled and unlabelled lines) in the real tokens.css
and deck.css, in headless Chrome or Edge at 1024x768, 1280x720, 1280x800 and 1920x1080, at its last stop and at rest. Pinned:
  - a label sits on the same baseline as its text (alone in its row the text stood at the row's top, the label above it);
  - the answer's first line follows the vote, no empty band between them;
  - a question that only says the claim again is not shown (it stays in the page);
  - at rest no vote button looks chosen (the right one is only coloured at the last stop);
  - the answer lines do not scroll.
Skips, and says so, when no Chrome or Edge is installed.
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
from test_audit_drawing import browser, browser_slots  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PASS, FAIL = [], []
UI = Path(sys.argv[1]) if sys.argv[1:] else SKILLS / "course-module-ui" / "templates"
SIZES = ((1024, 768), (1280, 720), (1280, 800), (1920, 1080))
CLAIM = "A burning gas leak is put out as soon as possible."
# (label or "", text) - the slide's three lines, then the reveal's three, as the script gave them
ROWS = (("LNG sheet", "shut off the flow at the valve if it is safe."), ("", "If not, withdraw and allow the fire to burn."),
        ("", "A jet fire burns until the fuel is cut off."), ("False", "the fuel comes first."),
        ("", "Re-ignition is possible while the source is active."), ("Not safe", "withdraw and let the fire burn."))


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("  ok    " if ok else "  FAIL  ") + name + (("  -> " + str(detail)[:600]) if detail and not ok else ""))


def rows_html():
    out = []
    for lab, txt in ROWS:
        head = '<b class="rl">%s</b><span class="sep">: </span>' % lab if lab else ""
        out.append('<p class="rvs"><span class="rv">%s<span class="rt">%s</span></span></p>' % (head, txt))
    return "".join(out)


def page(last):
    css = "".join('<link rel="stylesheet" href="%s">' % (UI / f).as_uri() for f in ("tokens.css", "deck.css"))
    probe = """<script>
window.addEventListener("load", function () {
  setTimeout(function () {
    var s = document.querySelector(".slide"), out = {rows: []}, vote = s.querySelector(".vote"), ans = s.querySelector(".answer");
    var base = function (el) {
      var i = document.createElement("i"); i.style.cssText = "display:inline-block;width:0;height:0";
      el.insertBefore(i, el.firstChild); var b = i.getBoundingClientRect().bottom; el.removeChild(i); return b;
    };
    s.querySelectorAll(".rv").forEach(function (rv) {
      var l = rv.querySelector(".rl"), t = rv.querySelector(".rt");
      if (l) { out.rows.push({label: l.textContent, off: Math.round((base(l) - base(t)) * 10) / 10}); }
    });
    var first = s.querySelector(".rv").getBoundingClientRect();
    out.gap = Math.round(first.top - vote.getBoundingClientRect().bottom);
    out.fs = parseFloat(getComputedStyle(s.querySelector(".ask")).fontSize);
    out.askShown = getComputedStyle(s.querySelector(".ask")).display !== "none";
    out.askText = s.querySelector(".ask").textContent;
    out.picked = s.querySelectorAll(".vote .picked").length;
    var bg = function (b) { return getComputedStyle(b).backgroundColor; };
    var bs = s.querySelectorAll(".vote button");
    out.okFilled = bg(s.querySelector(".vote button.ok")) !== bg(bs[0]);
    var w = s.querySelector(".words");
    out.scroll = w.scrollHeight - w.clientHeight;
    document.getElementById("out").textContent = JSON.stringify(out);
  }, 600);
});
</script>"""
    return ('<!DOCTYPE html><html><head><meta charset="utf-8">%s</head><body><section class="slide L-case side tight active"%s>'
            '<div class="pic"></div><div class="words">'
            '<p class="claim">%s</p><p class="ask said">True or false: a burning gas leak is put out as soon as possible.</p>'
            '<div class="vote"><button type="button" data-v="t"><span>True</span></button>'
            '<button type="button" data-v="f" class="ok"><span>False</span></button></div>'
            '<div class="answer reveal on">%s</div></div></section><pre id="out"></pre>%s</body></html>'
            % (css, " data-last" if last else "", CLAIM, rows_html(), probe))


def measure(exe, prof, f, w, h):
    p = browser_slots.run([exe, "--headless=new", "--disable-gpu", "--user-data-dir=" + prof, "--allow-file-access-from-files",
                           "--window-size=%d,%d" % (w, h), "--virtual-time-budget=4000", "--dump-dom", f.as_uri()],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    m = re.search(r'<pre id="out">(.*?)</pre>', p.stdout, re.S)
    return json.loads(unescape(m.group(1))) if m and m.group(1).strip() else None


def main():
    exe = browser()
    if not exe:
        print("  skip  no Chrome or Edge found - the claim answer rows were not measured")
        return 0
    tmp = Path(tempfile.mkdtemp(prefix="claim_rows_"))
    try:
        last, rest = tmp / "last.html", tmp / "rest.html"
        last.write_text(page(True), encoding="utf-8")
        rest.write_text(page(False), encoding="utf-8")
        for w, h in SIZES:
            r = measure(exe, str(tmp / "prof"), last, w, h)
            if not r:
                check("the claim slide was measured at %dx%d" % (w, h), False)
                continue
            size = "%dx%d" % (w, h)
            check("every label is on its text's baseline at " + size, len(r["rows"]) == 3 and all(abs(x["off"]) <= 1 for x in r["rows"]), r["rows"])
            check("the answer's first line follows the vote, no empty band, at " + size, 0 <= r["gap"] <= 1.4 * r["fs"], r["gap"])
            check("a question that only says the claim again is not shown at " + size, not r["askShown"] and "burning gas leak" in r["askText"], r)
            check("the answer lines do not scroll at " + size, r["scroll"] <= 0, r["scroll"])
            check("the right vote is coloured at the last stop at " + size, r["okFilled"], r)
            q = measure(exe, str(tmp / "prof"), rest, w, h)
            check("at rest no vote button looks chosen at " + size, bool(q) and q["picked"] == 0 and not q["okFilled"], q)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
