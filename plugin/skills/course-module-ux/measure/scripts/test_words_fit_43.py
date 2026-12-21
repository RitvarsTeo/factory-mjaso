# -*- coding: utf-8 -*-
"""test_words_fit_43 - the words column of a case and of a steps slide fits the 4:3 tablet (IGF M02 s03, M02 s04, M05 s09).

    python test_words_fit_43.py

Draws three slides of 48-54 words with deck_render.py - a case with its four choices, a worked example with its question
and answer, a claim with its vote, its lines and its reveal - each beside a drawing, in the real tokens.css, deck.css and
gb_deck.js, in headless Chrome or Edge at 1024x768, and measures whether the words column (and the slide) scrolls. The body
type is already at the 22 px floor there, so the engine's fit loop cannot step it down: the layout's spacing has to give.
Pinned: no scroll at 1024x768 (and none at 1280x720, 1280x800 and 1920x1080), and the type never under 22 px. A claim
slide of 54 words (the claim, the question, the vote, three facts, a three-line reveal) holds at every size, and so does a section whose photograph is the ground with its picture side on the left (the slide
itself never scrolls). Skips, and says so, when no Chrome or Edge is installed.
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
UI = SKILLS / "course-module-ui" / "templates"
ENGINE = SKILLS / "course-module-ux" / "assets" / "gb_deck.js"
SIZES = ((1024, 768), (1280, 720), (1280, 800), (1920, 1080))


def svg(ar):
    w = 400
    return ('<svg viewBox="0 0 %d %d" xmlns="http://www.w3.org/2000/svg"><rect x="10" y="10" width="%d" height="%d" fill="#dde"/>'
            '<text x="30" y="60" font-size="20">Figure</text></svg>' % (w, round(w / ar), w - 20, round(w / ar) - 20))


def slide(**kw):
    c = {"attrs": {"id": "s03", "data-title": "T", "data-cue": "Say: the cue.", "data-kind": "Theory"}, "kind": "slide",
         "label": "Theory", "place": "M02 - 3 / 20", "n": 3, "field": "text", "fig": svg(kw.get("fig_ar", 1.333)), "is_photo": False}
    c.update(kw)
    c["lines"] = list(enumerate(kw.get("lines") or [], 1))
    c["words"] = sum(dr.wc(x) for _, x in c["lines"]) + dr.wc(c.get("ask") or "") + dr.wc(c.get("claim") or "") \
        + sum(dr.wc(x) for x in c.get("reveal_lines") or [])
    return c


CASES = {
    "case with four choices (M02 s03)": slide(
        layout="case", side="left", tone="dark", title="Case: the vent outlet near the air intake", fig_ar=1.333,
        lines=["Pre-delivery walk-round.", "Tank vent outlet: 7 m from the accommodation air intake.",
               "Vent exit: 6.5 m above the working walkway."],
        ask="What do you report?",
        options=["Nothing: the exit clears the 6 m walkway rule", "Outlet too close: normally 10 m from air intakes",
                 "Add a gas detector at the air intake", "Raise the exit to B/3 above the deck"],
        correct=1, why_lines=["Right: normally at least 10 m from the nearest air intake"],
        reveal_lines=["Height is met, but the distance rule is not"]),
    "worked example (M02 s04)": slide(
        layout="steps", side="right", title="Worked example: refrigerated ammonia", fig_ar=1.778,
        lines=["Fuel kept | refrigerated liquid", "Tank types | A, B or membrane", "Choose Type B | partial barrier",
               "Ship provides | drainage and detection"],
        ask="Your turn: hydrogen as a cryogenic liquid, so only Type C fits. What barrier does it need?",
        reveal_lines=["Barrier - none required", "Why - leaks through the wall are extremely unlikely"]),
    "claim with its reveal (M05 s09)": slide(
        layout="case", side="right", share="half", tone="light", title="Does the IGF Code replace the ISM Code?", fig_ar=1.333,
        claim="A ship built to the IGF Code needs no safety management system.", claim_is=False,
        lines=["ISM Code: the accepted standard for safe ship management.",
               "SOLAS chapter IX requires the ISM Code.",
               "IGF Code: a fuel handling manual on board."],
        ask="True or false: a ship built to the IGF Code needs no safety management system.",
        reveal_lines=["False - the two codes work together."]),
    # a claim slide at its word limit: the claim, the question, the vote, three facts and a three-line reveal (IGF M05 s09,
    # M10 s01f), also with labelled fact lines on the dark ground (M08 s01d)
    "claim, facts and a three-line reveal, 54 words (M05 s09, M10 s01f)": slide(
        layout="case", side="right", share="half", tone="light", title="Does the IGF Code replace the ISM Code?", fig_ar=1.333,
        claim="A ship built to the IGF Code needs no safety management system.", claim_is=False,
        lines=["ISM Code: the only internationally accepted standard for safe ship management.",
               "Complying with the ISM Code is required under SOLAS chapter IX.",
               "IGF Code: copy on board, fuel handling manual, emergency procedures."],
        ask="True or false: a ship built to the IGF Code needs no safety management system.",
        reveal_lines=["False - the two codes work together.", "The ISM Code is required under SOLAS IX.",
                      "The IGF Code adds a fuel handling manual."]),
    "table of four rows, 61 words, beside a drawing (M12 s01d)": slide(
        layout="table", side="right", share="half", tone="light", title="Four routes of a spill response", fig_ar=1.333,
        lines=["Route | Who acts | First move", "Vapour release | Duty officer sounds the alarm | Stop the transfer and isolate the line",
               "Liquid spill on deck | Deck crew with the fire team | Contain the spill and keep ignition sources away",
               "Leak at a hose connection | Bunker supervisor | Close the valves, then cool the connection with water spray",
               "Gas in an enclosed space | Nobody enters | Ventilate from outside and test the air before anyone goes in"]),
    "section with its photograph as the ground, picture side left (M11 s01)": slide(
        layout="section", side="left", share="most", tone="dark", title="Authorised first, then the work",
        fig='<img src="x.jpg" alt="x">', is_photo=True, aspect=1.3333,
        lines=["A permit to work states what work is to be done and when.", "The IGF Code sets the rule for enclosed spaces.",
               "The IGF Code sets the rule for hot work."]),
    "claim on the dark ground, labelled facts, 54 words (M08 s01d)": slide(
        layout="case", side="left", share="half", tone="dark", title="Do two LNG sheets agree?", fig_ar=1.5,
        claim="Every LNG sheet gives the same property values.", claim_is=False,
        lines=["Boiling point: Enagas -161 C, TotalEnergies -166 to -157 C", "Flash point: Enagas -188 C, TotalEnergies not applicable",
               "Lower limit: Enagas 4.4 %, TotalEnergies 5 %"],
        ask="True or false: every LNG sheet gives the same property values.",
        reveal_lines=["False - each supplier states its own values.", "Rule - quote the sheet of your own fuel, with its date.",
                      "Rule - not applicable is no number, never zero."]),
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
    var w = s.querySelector(".words"), fs = parseFloat(getComputedStyle(w).fontSize), min = fs;
    Array.prototype.forEach.call(w.querySelectorAll("p,li,button,span"), function (el) {
      if (el.textContent.trim() && !el.children.length) { min = Math.min(min, parseFloat(getComputedStyle(el).fontSize)); }
    });
    document.getElementById("out").textContent = JSON.stringify({words: w.scrollHeight - w.clientHeight,
      slide: s.scrollHeight - s.clientHeight, fs: fs, min: min, vw: innerWidth, vh: innerHeight, wh: w.clientHeight,
      gap: getComputedStyle(w).rowGap});
  }, 900);
});
</script>"""
    return ('<!DOCTYPE html><html><head><meta charset="utf-8">%s</head><body><main id="stage">%s</main>'
            '<div id="chrome"><button class="cbtn"></button></div><pre id="out"></pre><script src="%s"></script>%s</body></html>'
            % (css, html, ENGINE.as_uri(), probe))


def measure(exe, prof, f, w, h):
    p = browser_slots.run([exe, "--headless=new", "--disable-gpu", "--user-data-dir=" + prof, "--allow-file-access-from-files",
                           "--window-size=%d,%d" % (w + 16, h + 95), "--virtual-time-budget=4000", "--dump-dom", f.as_uri()],  # the window frame takes 16 x 95 px: the page is w x h
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    m = re.search(r'<pre id="out">(.*?)</pre>', p.stdout, re.S)
    return json.loads(unescape(m.group(1))) if m and m.group(1).strip() else None


def main():
    exe = browser()
    if not exe:
        print("  skip  no Chrome or Edge found - the words column was not measured")
        return 0
    tmp = Path(tempfile.mkdtemp(prefix="words_fit_43_"))
    try:
        for i, (name, c) in enumerate(CASES.items()):
            f = tmp / ("case%d.html" % i)
            f.write_text(page(c), encoding="utf-8")
            for w, h in SIZES:
                r = measure(exe, str(tmp / "prof"), f, w, h)
                ok = bool(r) and (r["vw"], r["vh"]) == (w, h) and r["words"] <= 1 and r["slide"] <= 1 and r["min"] >= 21.9
                check("%s: the words column does not scroll at %dx%d, type not under 22 px" % (name, w, h), ok, r)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
