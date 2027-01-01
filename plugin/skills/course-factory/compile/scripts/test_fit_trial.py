# -*- coding: utf-8 -*-
"""test_fit_trial - a script is laid out with stand-in pictures before anybody approves it.

    python test_fit_trial.py

A stand-in for every slot of the shape its script asks for; a slide with far too many words is named, its neighbours are
not; nothing is written in the course. The browser part is skipped, and said, where there is no Chrome or Edge.
"""
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(os.path.dirname(os.path.dirname(HERE)), "scripts"))
import build_module as bm  # noqa: E402
import fit_trial as ft  # noqa: E402

bad = 0


def check(name, ok, got=""):
    global bad
    bad += 0 if ok else 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "\n       got: %s" % str(got)[:1200]))


def slide(sid, layout, kind, lines, **kw):
    vk = {"photo": "photo", "figure": "schematic", "3d": "model_3d"}[kind]
    return dict({"id": sid, "kind": "slide", "title": "Pump " + sid, "text": "\n".join(lines), "layout": layout, "visual_kind": vk,
                 "visual": "a pump", "picture": {"kind": kind, "aspect": "4:3", "shows": "a pump"}, "minutes": 3,
                 "notes": "Say: the pump."}, **kw)


LONG = " ".join("cargo pump suction valve closes before the line drains".split() * 9)
SCRIPT = {"module": 1, "title": "Pumps", "course_language": "English", "operator_language": "en", "screens": [
    slide("s01", "section", "photo", ["Open the valve first"]),
    slide("s02", "compare", "photo", ["Gear | small and even", "Screw | large and quiet"]),
    slide("s03", "pins", "photo", ["Suction", "Discharge", "Vent"]),
    slide("s04", "figure-stage", "figure", ["Suction side", "Discharge side"]),
    slide("s05", "steps", "3d", [LONG, LONG, LONG, LONG]),
    slide("s06", "number", "photo", ["12 bar", "is the most the line holds"]),
]}


def main():
    tmp = tempfile.mkdtemp(prefix="cf_fit_trial_test_")
    try:
        course = os.path.join(tmp, "course")
        os.makedirs(os.path.join(course, "working_claude", "script"))
        os.makedirs(os.path.join(course, "source_files"))
        io.open(os.path.join(course, "working_claude", "script", "M01.json"), "w", encoding="utf-8").write(json.dumps(SCRIPT))
        listed = lambda: sorted(os.path.join(r, f) for r, _, fs in os.walk(course) for f in fs)
        before = listed()
        m, f = os.path.join(tmp, "module01"), os.path.join(tmp, "figs")
        os.makedirs(f)
        by = {s["id"]: ft.stand_in(SCRIPT, s, m, f) for s in SCRIPT["screens"]}
        check("a compare slide gets one stand-in a thing, with the name and the line its script gives",
              [(x["name"], x["line"]) for x in by["s02"]["items"]] == [("Gear", "small and even"), ("Screw", "large and quiet")], by["s02"])
        check("a pins slide gets a pin for every line, inside the picture",
              sorted(by["s03"]["spots"]) == ["1", "2", "3"] and all(0 < x < 1600 and 0 < y < 1200 for x, y in by["s03"]["spots"].values()), by["s03"])
        check("a drawing or a 3D scene gets a plain drawing, never a photograph", by["s04"]["figure"].endswith(".svg") and
              by["s05"]["figure"].endswith(".svg") and by["s01"]["figure"].endswith(".png"), by)
        code, lines = ft.trial(course, 1, audit=lambda *a: (None, "the browser died"))
        check("a browser that dies is not measured (2), never clean", code == 2 and "not measured" in lines[0], (code, lines))
        if bm.browser_audit() is None:
            print("skip  no Chrome or Edge: the layout itself was not measured")
        else:
            code, lines = ft.trial(course, 1, sizes=((1024, 768),))
            txt = "\n".join(lines)
            check("the slide with far too many words is named, and only that one", code == 1 and "s05 - steps: DOES NOT FIT" in txt and
                  txt.count("DOES NOT FIT") == 1 and "5 of 6 slides fit" in txt, txt)
        check("the course is only read", listed() == before, set(listed()) - set(before))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%s" % ("all passed" if not bad else "%d FAILED" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
